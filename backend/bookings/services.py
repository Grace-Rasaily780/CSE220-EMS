"""Rules that change inventory. Every path that touches availability locks the tier row first."""
import re
from datetime import timedelta

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from events.models import Event, TicketTier

from . import emails
from .models import HOLD_MINUTES, Booking, Hold, Payment, PromoCode, Ticket, WaitlistEntry

REFUND_CUTOFF = timedelta(hours=48)


def fail(message):
    raise ValidationError({"detail": message})


@transaction.atomic
def create_hold(user, tier_id, quantity):
    tier = TicketTier.objects.select_for_update().select_related("event").filter(pk=tier_id).first()
    if tier is None or not Event.public().filter(pk=tier.event_id).exists():
        fail("This ticket is not available.")
    now = timezone.now()
    if not tier.sales_start <= now <= tier.sales_end:
        fail("This ticket is not on sale right now.")
    Hold.objects.filter(user=user, tier__event=tier.event).delete()  # one checkout per event at a time
    if quantity > tier.remaining:
        fail(f"Only {tier.remaining} ticket(s) left." if tier.remaining else "This tier is sold out.")
    return Hold.objects.create(user=user, tier=tier, quantity=quantity, expires_at=now + timedelta(minutes=HOLD_MINUTES))


def apply_promo(hold, code):
    promo = PromoCode.objects.filter(event=hold.tier.event, code=code.strip().upper()).first()
    if promo is None:
        fail("That promo code is not valid for this event.")
    if not promo.is_usable:
        fail("That promo code has expired or reached its usage limit.")
    hold.promo = promo
    hold.save(update_fields=["promo"])


def gateway_accepts(method, account):
    """Simulated gateway: numbers ending 0002 are declined."""
    digits = re.sub(r"[\s-]", "", account)
    expected = r"\d{16}" if method == "card" else r"\d{10}"
    if not re.fullmatch(expected, digits):
        fail("Enter a 16-digit card number." if method == "card" else "Enter a 10-digit wallet number.")
    return not digits.endswith("0002")


def pay(user, hold_id, method, account):
    """Return the new booking, or None when the gateway declines (the hold stays until it expires)."""
    with transaction.atomic():
        hold = Hold.objects.select_for_update().filter(pk=hold_id, user=user).first()
        if hold is None:
            fail("This checkout no longer exists. Select your tickets again.")
        if hold.expires_at <= timezone.now():
            fail("Your 10-minute hold expired. Select your tickets again.")
        tier = TicketTier.objects.select_for_update().select_related("event").get(pk=hold.tier_id)
        if not Event.public().filter(pk=tier.event_id).exists():
            fail("This event is no longer on sale.")
        promo = None
        if hold.promo_id:
            promo = PromoCode.objects.select_for_update().get(pk=hold.promo_id)
            if not promo.is_usable:
                fail("The promo code is no longer usable. Remove it and pay again.")
        hold.tier, hold.promo = tier, promo
        total = hold.total
        if total:
            if method not in ("card", "wallet"):
                fail("Choose card or wallet.")
            if not gateway_accepts(method, account):
                Payment.objects.create(user=user, method=method, amount=total, succeeded=False)
                return None
        booking = Booking.objects.create(user=user, tier=tier, promo=promo, total=total)
        Ticket.objects.bulk_create([Ticket(booking=booking) for _ in range(hold.quantity)])
        Payment.objects.create(user=user, booking=booking, method=method if total else "free", amount=total, succeeded=True)
        if promo:
            promo.used_count += 1
            promo.save(update_fields=["used_count"])
        hold.delete()
        WaitlistEntry.objects.filter(event=tier.event, user=user).delete()
        emails.confirmation(booking)
    return booking


def can_cancel(booking):
    if booking.status != Booking.Status.CONFIRMED or booking.tickets.filter(checked_in_at__isnull=False).exists():
        return False
    event = booking.tier.event
    return event.status == Event.Status.CANCELLED or timezone.now() <= event.start_at - REFUND_CUTOFF


@transaction.atomic
def cancel_booking(booking_id, user):
    booking = Booking.objects.select_for_update().filter(pk=booking_id, user=user).first()
    if booking is None:
        return None
    if booking.status != Booking.Status.CONFIRMED:
        fail("This booking is already cancelled.")
    TicketTier.objects.select_for_update().get(pk=booking.tier_id)
    if not can_cancel(booking):
        fail("Bookings cannot be cancelled within 48 hours of the event, or after check-in.")
    booking.status = Booking.Status.CANCELLED
    booking.refund_status = Booking.Refund.REQUESTED if booking.total else Booking.Refund.NONE
    booking.save(update_fields=["status", "refund_status"])
    booking.tickets.update(cancelled=True)
    emails.booking_cancelled(booking)
    notify_waitlist(booking.tier.event)
    return booking


def notify_waitlist(event):
    """Tell the longest-waiting person that tickets were released (FIFO, one per release)."""
    if not Event.public().filter(pk=event.pk).exists():
        return
    entry = WaitlistEntry.objects.select_for_update().filter(event=event, notified_at__isnull=True).first()
    if entry:
        entry.notified_at = timezone.now()
        entry.save(update_fields=["notified_at"])
        emails.tickets_available(event, entry.user)


def check_in(event, code):
    """Return (result, ticket): 'valid', 'used' or 'invalid' (FR-13)."""
    with transaction.atomic():
        try:
            ticket = (Ticket.objects.select_for_update(of=("self",)).select_related("booking__tier", "booking__user")
                      .get(code=code, booking__tier__event=event))
        except (Ticket.DoesNotExist, ValueError, TypeError, ValidationError, DjangoValidationError):
            return "invalid", None
        if ticket.cancelled or event.status == Event.Status.CANCELLED:
            return "invalid", ticket
        if ticket.checked_in_at:
            return "used", ticket
        ticket.checked_in_at = timezone.now()
        ticket.save(update_fields=["checked_in_at"])
        return "valid", ticket
