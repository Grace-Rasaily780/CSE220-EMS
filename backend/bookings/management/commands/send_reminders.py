from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from bookings import emails
from bookings.models import Booking


class Command(BaseCommand):
    help = "Email attendees whose event starts within 24 hours. Run hourly from cron."

    def handle(self, *args, **options):
        now = timezone.now()
        with transaction.atomic():  # skip_locked: overlapping runs never send twice
            due = list(Booking.objects.select_for_update(of=("self",), skip_locked=True).filter(
                status=Booking.Status.CONFIRMED, reminded_at__isnull=True, tier__event__status="published",
                tier__event__start_at__gt=now, tier__event__start_at__lte=now + timedelta(hours=24),
            ).select_related("tier__event", "user"))
            for booking in due:
                emails.reminder(booking)
                booking.reminded_at = now
                booking.save(update_fields=["reminded_at"])
        self.stdout.write(f"{len(due)} reminder(s) sent.")
