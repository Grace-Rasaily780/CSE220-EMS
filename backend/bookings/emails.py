import logging

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

log = logging.getLogger(__name__)


def send(user, subject, body):
    """Send after the transaction commits. A mail failure is logged and never undoes a booking."""

    def deliver():
        try:
            send_mail(subject, body, None, [user.email])
        except Exception:
            log.exception("Could not send %r to user %s", subject, user.pk)

    transaction.on_commit(deliver)


def _when(event):
    return f"{timezone.localtime(event.start_at):%d %b %Y, %H:%M}"


def confirmation(booking):
    event = booking.tier.event
    tickets = "\n".join(f"  Ticket ID: {t.code}" for t in booking.tickets.all())
    send(booking.user, f"Booking {booking.reference} confirmed",
         f"{event.title}\n{event.venue}, {_when(event)}\n{booking.tier.name}, total Rs. {booking.total}\n\n{tickets}\n\n"
         f"Your QR e-tickets: {settings.FRONTEND_URL}/bookings/{booking.pk}")


def booking_cancelled(booking):
    send(booking.user, f"Booking {booking.reference} cancelled",
         f"Your booking for {booking.tier.event.title} is cancelled. A refund of Rs. {booking.total} has been requested.")


def event_cancelled(event, users):
    for user in users:
        send(user, f"{event.title} has been cancelled",
             f"The organizer cancelled {event.title} ({_when(event)}).\n"
             f"Request your refund from {settings.FRONTEND_URL}/bookings")


def reminder(booking):
    event = booking.tier.event
    send(booking.user, f"Reminder: {event.title} is within 24 hours",
         f"{event.venue}, {_when(event)}\nTickets: {settings.FRONTEND_URL}/bookings/{booking.pk}")


def tickets_available(event, user):
    send(user, f"Tickets available for {event.title}",
         f"A ticket was released. It is first come, first served: {settings.FRONTEND_URL}/events/{event.pk}")
