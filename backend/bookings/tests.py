import threading
from datetime import timedelta
from decimal import Decimal

from django.core import mail
from django.core.cache import cache
from django.core.management import call_command
from django.db import connection
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from accounts.models import User
from events.models import Category, Event

from . import services
from .models import Booking, Hold, Payment, PromoCode, WaitlistEntry

CARD, DECLINED = "4111111111111111", "4000000000000002"


def make_user(email, role="attendee", status=""):
    return User.objects.create_user(email, "s3cure-pass-123", first_name=email.split("@")[0], role=role, organizer_status=status)


def make_event(quantity=5, price="500", starts_in=timedelta(days=10)):
    organizer = make_user("org@example.com", "organizer", "approved")
    start = timezone.now() + starts_in
    event = Event.objects.create(organizer=organizer, category=Category.objects.get_or_create(name="Concert")[0],
                                 title="Jazz Night", description="d", venue="Hall", start_at=start,
                                 end_at=start + timedelta(hours=2), capacity=100, status="published")
    tier = event.tiers.create(name="General", price=price, quantity=quantity,
                              sales_start=timezone.now() - timedelta(days=1), sales_end=start)
    return event, tier


class Base(TestCase):
    def setUp(self):
        cache.clear()
        self.event, self.tier = make_event()
        self.ann, self.bob = make_user("ann@example.com"), make_user("bob@example.com")

    def api(self, user, method, path, data=None):
        self.client.force_login(user)
        with self.captureOnCommitCallbacks(execute=True):  # deliver queued emails
            return getattr(self.client, method)(f"/api/{path}", data, content_type="application/json")

    def hold(self, user, quantity=1):
        return self.api(user, "post", "holds", {"tier": self.tier.pk, "quantity": quantity})

    def pay(self, user, hold_id, account=CARD):
        return self.api(user, "post", f"holds/{hold_id}/pay", {"method": "card", "account": account})

    def book(self, user, quantity=1):
        response = self.pay(user, self.hold(user, quantity).json()["id"])
        self.assertEqual(response.status_code, 201, response.content)
        return Booking.objects.get(pk=response.json()["id"])

    def left(self):
        return self.tier.remaining


class CheckoutTests(Base):
    def test_hold_reduces_availability_and_expires(self):
        self.assertEqual(self.hold(self.ann, 3).status_code, 201)
        self.assertEqual(self.left(), 2)
        self.assertEqual(self.hold(self.bob, 3).status_code, 400)
        Hold.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.left(), 5)

    def test_quantity_limits(self):
        for quantity in (0, 11, 6):
            self.assertEqual(self.hold(self.ann, quantity).status_code, 400, quantity)

    def test_new_hold_replaces_own_old_hold(self):
        self.hold(self.ann, 4)
        self.assertEqual(self.hold(self.ann, 5).status_code, 201)
        self.assertEqual(Hold.objects.count(), 1)

    def test_payment_success(self):
        booking = self.book(self.ann, 3)
        self.assertEqual(booking.total, Decimal("1500.00"))
        self.assertEqual(len({t.code for t in booking.tickets.all()}), 3)
        self.assertEqual((self.left(), Hold.objects.count()), (2, 0))
        self.assertIn(str(booking.tickets.first().code), mail.outbox[-1].body)

    def test_declined_payment_keeps_hold_and_sends_nothing(self):
        hold = self.hold(self.ann).json()["id"]
        self.assertEqual(self.pay(self.ann, hold, DECLINED).status_code, 402)
        self.assertEqual((Booking.objects.count(), Hold.objects.count(), len(mail.outbox)), (0, 1, 0))
        self.assertFalse(Payment.objects.get().succeeded)

    def test_expired_and_double_and_foreign_payment(self):
        hold = self.hold(self.ann).json()["id"]
        self.assertEqual(self.pay(self.bob, hold).status_code, 400)
        Hold.objects.update(expires_at=timezone.now())
        self.assertEqual(self.pay(self.ann, hold).status_code, 400)
        hold = self.hold(self.ann).json()["id"]
        self.assertEqual(self.pay(self.ann, hold).status_code, 201)
        self.assertEqual(self.pay(self.ann, hold).status_code, 400)
        self.assertEqual(Booking.objects.count(), 1)

    def test_booking_is_private(self):
        booking = self.book(self.ann)
        self.assertEqual(self.api(self.bob, "get", f"bookings/{booking.pk}").status_code, 404)
        self.assertEqual(self.api(self.bob, "post", f"bookings/{booking.pk}/cancel").status_code, 404)

    def test_promo_codes(self):
        promo = PromoCode.objects.create(event=self.event, code="EARLY20", percent=20, max_uses=1,
                                         expires_at=timezone.now() + timedelta(days=1))
        hold = self.hold(self.ann).json()["id"]
        self.assertEqual(self.api(self.ann, "post", f"holds/{hold}/promo", {"code": "nope"}).status_code, 400)
        self.assertEqual(self.api(self.ann, "post", f"holds/{hold}/promo", {"code": "early20"}).json()["total"], "400.00")
        self.pay(self.ann, hold)
        promo.refresh_from_db()
        self.assertEqual(promo.used_count, 1)
        other = self.hold(self.bob).json()["id"]
        self.assertEqual(self.api(self.bob, "post", f"holds/{other}/promo", {"code": "EARLY20"}).status_code, 400)


class CancelAndWaitlistTests(Base):
    def starts_in(self, delta):
        start = timezone.now() + delta
        Event.objects.update(start_at=start, end_at=start + timedelta(hours=2))

    def cancel(self, booking):
        return self.api(booking.user, "post", f"bookings/{booking.pk}/cancel")

    def test_48_hour_rule(self):
        booking = self.book(self.ann)
        self.starts_in(timedelta(hours=47))
        self.assertEqual(self.cancel(booking).status_code, 400)
        self.starts_in(timedelta(hours=49))
        response = self.cancel(booking)
        self.assertEqual((response.json()["status"], response.json()["refund_status"]), ("cancelled", "requested"))
        self.assertEqual(self.left(), 5)
        self.assertEqual(self.cancel(booking).status_code, 400)

    def test_cancelled_event_allows_late_refund_and_emails_attendees(self):
        booking = self.book(self.ann)
        self.starts_in(timedelta(hours=5))
        mail.outbox.clear()
        self.api(self.event.organizer, "post", f"organizer/events/{self.event.pk}/cancel")
        self.assertEqual([m.to for m in mail.outbox], [["ann@example.com"]])
        self.assertEqual(self.cancel(booking).status_code, 200)

    def test_waitlist_is_fifo(self):
        path = f"events/{self.event.pk}/waitlist"
        self.assertEqual(self.api(self.bob, "post", path).status_code, 400)  # not sold out yet
        first, second = self.book(self.ann, 4), self.book(self.ann, 1)
        for user in (self.bob, make_user("cat@example.com")):
            self.assertEqual(self.api(user, "post", path).status_code, 201)
            self.api(user, "post", path)
        self.assertEqual(WaitlistEntry.objects.count(), 2)
        mail.outbox.clear()
        self.cancel(first)
        self.cancel(second)
        notices = [m.to[0] for m in mail.outbox if "available" in m.subject]
        self.assertEqual(notices, ["bob@example.com", "cat@example.com"])

    def test_reminders_sent_once(self):
        booking = self.book(self.ann)
        self.starts_in(timedelta(hours=20))
        mail.outbox.clear()
        for _ in range(2):
            with self.captureOnCommitCallbacks(execute=True):
                call_command("send_reminders", stdout=open("/dev/null", "w"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Reminder", mail.outbox[0].subject)
        booking.refresh_from_db()
        self.assertIsNotNone(booking.reminded_at)


class GateAndReportTests(Base):
    def check(self, user, code, event=None):
        return self.api(user, "post", f"gate/events/{(event or self.event).pk}/check-in", {"code": str(code)})

    def test_check_in(self):
        ticket = self.book(self.ann).tickets.get()
        staff = make_user("gate@example.com", "gate_staff")
        self.assertEqual(self.check(staff, ticket.code).status_code, 403)  # not assigned yet
        self.event.gate_staff.add(staff)
        first = self.check(staff, ticket.code).json()
        self.assertEqual(first["result"], "valid")
        again = self.check(staff, ticket.code).json()
        self.assertEqual((again["result"], again["checked_in_at"]), ("used", first["checked_in_at"]))
        for bad in ("nonsense", "00000000-0000-0000-0000-000000000000", ""):
            self.assertEqual(self.check(staff, bad).json()["result"], "invalid", bad)
        self.assertEqual(self.check(self.ann, ticket.code).status_code, 403)

    def test_cancelled_ticket_is_invalid(self):
        booking = self.book(self.ann)
        code = booking.tickets.get().code
        self.api(self.ann, "post", f"bookings/{booking.pk}/cancel")
        self.assertEqual(self.check(self.event.organizer, code).json()["result"], "invalid")

    def test_report_and_export(self):
        self.book(self.ann, 2)
        self.api(self.bob, "post", f"bookings/{self.book(self.bob).pk}/cancel")
        User.objects.filter(pk=self.ann.pk).update(first_name="=HYPERLINK(1)")
        path = f"organizer/events/{self.event.pk}/report"
        totals = self.api(self.event.organizer, "get", path).json()["totals"]
        self.assertEqual((totals["sold"], totals["remaining"], totals["revenue"]), (2, 3, 1000.0))
        text = self.api(self.event.organizer, "get", path + ".csv").content.decode("utf-8-sig")
        self.assertIn("'=HYPERLINK(1)", text)
        other = make_user("o2@example.com", "organizer", "approved")
        for user in (other, self.ann):
            self.assertEqual(self.api(user, "get", path).status_code, 403)

    def test_tier_with_bookings_is_protected(self):
        self.book(self.ann, 2)
        organizer = self.event.organizer
        self.assertEqual(self.api(organizer, "delete", f"organizer/tiers/{self.tier.pk}").status_code, 400)
        self.assertEqual(self.api(organizer, "patch", f"organizer/tiers/{self.tier.pk}", {"quantity": 1}).status_code, 400)


class AdminTests(Base):
    def setUp(self):
        super().setUp()
        self.admin = User.objects.create_superuser("root@example.com", "s3cure-pass-123")

    def test_rejected_organizer_is_emailed(self):
        organizer = make_user("new-org@example.com", "organizer", "pending")
        self.client.force_login(self.admin)
        self.client.post("/admin/accounts/user/", {"action": "reject", "_selected_action": [organizer.pk, self.ann.pk]})
        self.assertEqual([m.to for m in mail.outbox], [["new-org@example.com"]])

    def test_admin_sees_sales_and_attendance(self):
        ticket = self.book(self.ann, 2).tickets.first()
        services.check_in(self.event, str(ticket.code))
        self.client.force_login(self.admin)
        page = self.client.get("/admin/events/event/")
        row = page.context["cl"].result_list[0]
        admin_view = page.context["cl"].model_admin
        self.assertEqual([getattr(admin_view, name)(row) for name in ("sold", "remaining", "revenue", "checked_in")],
                         [2, 3, Decimal("1000.00"), 1])


class OversellTests(TransactionTestCase):
    """NFR-02: real concurrent transactions, so no TestCase wrapper."""

    def test_last_ticket_goes_to_exactly_one_buyer(self):
        _, tier = make_event(quantity=1)
        users = [make_user(f"u{i}@example.com") for i in range(8)]
        start, results = threading.Barrier(len(users)), []

        def buy(user):
            try:
                start.wait()
                services.create_hold(user, tier.pk, 1)
                results.append(True)
            except ValidationError:
                results.append(False)
            finally:
                connection.close()

        threads = [threading.Thread(target=buy, args=(u,)) for u in users]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual((len(results), results.count(True), Hold.objects.count()), (8, 1, 1))
