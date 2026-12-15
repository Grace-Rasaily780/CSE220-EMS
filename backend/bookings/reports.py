import csv

from django.http import HttpResponse
from django.utils import timezone

from .models import Booking, Ticket


def summary(event):
    tiers = []
    for tier in event.tiers.all():
        confirmed = Booking.objects.filter(tier=tier, status=Booking.Status.CONFIRMED)
        valid = Ticket.objects.filter(booking__in=confirmed)
        tiers.append({"name": tier.name, "sold": valid.count(), "remaining": tier.remaining,
                      "revenue": sum((b.total for b in confirmed), start=0),
                      "checked_in": valid.filter(checked_in_at__isnull=False).count()})
    totals = {key: sum(t[key] for t in tiers) for key in ("sold", "remaining", "revenue", "checked_in")}
    return {"event": event.title, "tiers": tiers, "totals": totals}


def _safe(value):
    """Stop a spreadsheet from running user text as a formula."""
    text = str(value)
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def csv_response(events):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="sales-report.csv"'
    response.write("﻿")  # lets Excel detect UTF-8
    out = csv.writer(response)
    out.writerow(["Event", "Booking ID", "Booked At", "Attendee", "Email", "Tier", "Tickets", "Checked In",
                  "Promo Code", "Total", "Status", "Refund"])
    bookings = (Booking.objects.filter(tier__event__in=events).select_related("tier__event", "user", "promo")
                .prefetch_related("tickets").order_by("created_at"))
    revenue = 0
    for b in bookings:
        tickets = b.tickets.all()
        revenue += b.total if b.status == Booking.Status.CONFIRMED else 0
        out.writerow([_safe(v) for v in (
            b.tier.event.title, b.reference, f"{timezone.localtime(b.created_at):%Y-%m-%d %H:%M}", b.user.first_name,
            b.user.email, b.tier.name, len(tickets), sum(1 for t in tickets if t.checked_in_at),
            b.promo.code if b.promo else "", b.total, b.status, b.refund_status)])
    out.writerow(["Gross revenue (confirmed)", "", "", "", "", "", "", "", "", revenue])
    return response
