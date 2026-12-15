import secrets
import uuid
from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from events.models import Event, TicketTier

MAX_TICKETS = 10
HOLD_MINUTES = 10


def new_reference():
    return "BK-" + secrets.token_hex(5).upper()


def discounted(amount, promo):
    if promo:
        amount = amount * (100 - promo.percent) / 100
    return Decimal(amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class PromoCode(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="promos")
    code = models.CharField(max_length=30)
    percent = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(100)])
    expires_at = models.DateTimeField()
    max_uses = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    used_count = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["event", "code"], name="promo_code_per_event")]

    @property
    def is_usable(self):
        return self.expires_at > timezone.now() and self.used_count < self.max_uses

    def __str__(self):
        return self.code


class Hold(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="holds")
    tier = models.ForeignKey(TicketTier, on_delete=models.CASCADE, related_name="holds")
    quantity = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(MAX_TICKETS)])
    expires_at = models.DateTimeField()
    promo = models.ForeignKey(PromoCode, null=True, blank=True, on_delete=models.SET_NULL)

    @property
    def total(self):
        return discounted(self.tier.price * self.quantity, self.promo)


class Booking(models.Model):
    class Status(models.TextChoices):
        CONFIRMED = "confirmed"
        CANCELLED = "cancelled"

    class Refund(models.TextChoices):
        NONE = "none"
        REQUESTED = "requested"
        REFUNDED = "refunded"

    reference = models.CharField(max_length=20, unique=True, default=new_reference)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="bookings")
    tier = models.ForeignKey(TicketTier, on_delete=models.PROTECT, related_name="bookings")
    promo = models.ForeignKey(PromoCode, null=True, blank=True, on_delete=models.PROTECT)
    total = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.CONFIRMED)
    refund_status = models.CharField(max_length=10, choices=Refund.choices, default=Refund.NONE)
    created_at = models.DateTimeField(auto_now_add=True)
    reminded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.reference


class Ticket(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="tickets")
    code = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)  # what the QR encodes
    cancelled = models.BooleanField(default=False)
    checked_in_at = models.DateTimeField(null=True, blank=True)


class Payment(models.Model):
    """Outcome of one simulated charge. Card or wallet numbers are never stored (NFR-03)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    booking = models.ForeignKey(Booking, null=True, blank=True, on_delete=models.PROTECT, related_name="payments")
    method = models.CharField(max_length=10)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    succeeded = models.BooleanField()
    created_at = models.DateTimeField(auto_now_add=True)


class WaitlistEntry(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="waitlist")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    joined_at = models.DateTimeField(auto_now_add=True)
    notified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["joined_at", "id"]
        constraints = [models.UniqueConstraint(fields=["event", "user"], name="one_waitlist_entry")]
