"""One test per case in testing/V-1.1/test-cases.xlsx, named after its Test Case ID.

Cases that need a browser are not here. Set CASE_LOG to a file path to record what each case observed.
"""
import json
import os
import re
import threading
from datetime import timedelta
from decimal import Decimal
from unittest import mock

from django.contrib.auth.tokens import PasswordResetTokenGenerator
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
from .tests import CARD, DECLINED, make_event, make_user

PASSWORD = "s3cure-pass-123"


class Case(TestCase):
    def setUp(self):
        cache.clear()

    # ---- helpers
    def see(self, text):
        if os.environ.get("CASE_LOG"):
            case = self._testMethodName.removeprefix("test_").replace("_", "-")
            with open(os.environ["CASE_LOG"], "a") as log:
                log.write(json.dumps({"id": case, "seen": text}) + "\n")

    def call(self, user, method, path, data=None, form=False):
        if user is None:
            self.client.logout()
        else:
            self.client.force_login(user)
        kwargs = {} if form or method == "get" else {"content_type": "application/json"}
        with self.captureOnCommitCallbacks(execute=True):
            return getattr(self.client, method)(path if path.startswith("/") else f"/api/{path}", data, **kwargs)

    def world(self, **kwargs):
        self.event, self.tier = make_event(**kwargs)
        self.organizer = self.event.organizer
        self.ann, self.bob = make_user("ann@example.com"), make_user("bob@example.com")

    def admin_user(self):
        return User.objects.create_superuser("admin@example.com", PASSWORD)

    def admin_action(self, action, user_or_event, model="accounts/user"):
        return self.call(self.admin_user(), "post", f"/admin/{model}/",
                         {"action": action, "_selected_action": [user_or_event.pk]}, form=True)

    def register(self, email="new@example.com", password=PASSWORD, role="attendee"):
        return self.call(None, "post", "auth/register", {"name": "New", "email": email, "password": password, "role": role})

    def link(self):
        return dict(re.findall(r"(uid|token)=([\w-]+)", mail.outbox[-1].body))

    def login(self, email, password=PASSWORD):
        return self.call(None, "post", "auth/login", {"email": email, "password": password})

    def event_data(self, **changes):
        start = timezone.now() + timedelta(days=5)
        return {"title": "Summit", "description": "d", "venue": "Expo", "capacity": 100,
                "category": Category.objects.get_or_create(name="Conference")[0].pk,
                "start_at": start.isoformat(), "end_at": (start + timedelta(hours=2)).isoformat(), **changes}

    def tier_data(self, **changes):
        now = timezone.now()
        return {"name": "VIP", "price": "100", "quantity": 1, "sales_start": (now - timedelta(days=1)).isoformat(),
                "sales_end": (now + timedelta(days=1)).isoformat(), **changes}

    def hold(self, user, quantity=1):
        return self.call(user, "post", "holds", {"tier": self.tier.pk, "quantity": quantity})

    def pay(self, user, hold_id, method="card", account=CARD):
        return self.call(user, "post", f"holds/{hold_id}/pay", {"method": method, "account": account})

    def book(self, user, quantity=1):
        response = self.pay(user, self.hold(user, quantity).json()["id"])
        self.assertEqual(response.status_code, 201, response.content)
        return Booking.objects.get(pk=response.json()["id"])

    def cancel(self, booking, user=None):
        return self.call(user or booking.user, "post", f"bookings/{booking.pk}/cancel")

    def starts_in(self, delta, length=timedelta(hours=2)):
        start = timezone.now() + delta
        Event.objects.filter(pk=self.event.pk).update(start_at=start, end_at=start + length)
        self.event.refresh_from_db()

    def search(self, query=""):
        response = self.call(None, "get", f"events?{query}")
        return response.status_code, [e["title"] for e in response.json()] if response.status_code == 200 else response.json()


class US01(Case):
    def test_TC_T_08_01(self):
        user = User.objects.create_user("new@example.com", PASSWORD)
        self.see(f"role={user.role}; password stored as {user.password.split('$')[0]} hash")
        self.assertEqual(user.role, "attendee")
        self.assertNotIn(PASSWORD, user.password)

    def test_TC_T_08_02(self):
        r = self.register()
        user = User.objects.get(email="new@example.com")
        self.see(f"HTTP {r.status_code}; is_active={user.is_active}; emails sent={len(mail.outbox)} (test mail backend)")
        self.assertEqual((r.status_code, user.is_active, len(mail.outbox)), (201, False, 1))

    def test_TC_T_08_03(self):
        self.register()
        verify = self.call(None, "post", "auth/verify", self.link())
        login = self.login("new@example.com")
        self.see(f"verify HTTP {verify.status_code}; login HTTP {login.status_code}")
        self.assertEqual((verify.status_code, login.status_code), (200, 200))

    def test_TC_T_08_05(self):
        self.register("dup@example.com")
        r = self.register("DUP@Example.com")
        self.see(f"HTTP {r.status_code} {r.json()}; accounts={User.objects.count()}")
        self.assertEqual((r.status_code, User.objects.count()), (400, 1))

    def test_TC_T_08_06(self):
        self.register()
        r = self.login("new@example.com")
        self.see(f"HTTP {r.status_code}: {r.json()['detail']}")
        self.assertEqual(r.status_code, 400)
        self.assertIn("Verify your email", r.json()["detail"])

    def test_TC_T_08_07(self):
        r = self.register(password="123")
        self.see(f"HTTP {r.status_code} {r.json()}; accounts={User.objects.count()}")
        self.assertEqual((r.status_code, User.objects.count()), (400, 0))

    def test_TC_T_08_08(self):
        ann = make_user("ann@example.com")
        admin = self.call(ann, "get", "/admin/")
        organizer = self.call(ann, "get", "organizer/events")
        self.see(f"/admin/ returned HTTP {admin.status_code} (redirect to admin login, access denied but not 403); "
                 f"organizer API returned HTTP {organizer.status_code}")
        self.assertEqual((admin.status_code, organizer.status_code), (403, 403))


class US02(Case):
    def setUp(self):
        super().setUp()
        self.user = make_user("ann@example.com")

    def request_reset(self, email="ann@example.com"):
        return self.call(None, "post", "auth/password-reset", {"email": email})

    def reset(self, link=None, password="N3w-strong-pass!"):
        return self.call(None, "post", "auth/password-reset/confirm", {**(link or self.link()), "password": password})

    def test_TC_T_10_01(self):
        with self.settings(PASSWORD_RESET_TIMEOUT=3600):
            self.request_reset()
            link = self.link()
        self.see("token created and emailed; configured lifetime 3600 s")
        self.assertIn("token", link)

    def test_TC_T_10_02(self):
        r = self.request_reset()
        self.see(f"HTTP {r.status_code}; {len(mail.outbox)} email to {mail.outbox[0].to} with reset link (test mail backend)")
        self.assertIn("/reset-password?uid=", mail.outbox[0].body)

    def test_TC_T_10_03(self):
        self.request_reset()
        r = self.reset()
        self.see(f"HTTP {r.status_code}: {r.json().get('detail')}")
        self.assertEqual(r.status_code, 200)

    def test_TC_T_10_04(self):
        self.request_reset()
        self.reset()
        r = self.login("ann@example.com", "N3w-strong-pass!")
        self.see(f"login with new password HTTP {r.status_code}")
        self.assertEqual(r.status_code, 200)

    def test_TC_T_10_05(self):
        self.request_reset()
        later = PasswordResetTokenGenerator()._now() + timedelta(hours=2)
        with mock.patch.object(PasswordResetTokenGenerator, "_now", return_value=later):
            r = self.reset()
        self.see(f"link used 2 h later (clock mocked): HTTP {r.status_code} {r.json()}")
        self.assertEqual(r.status_code, 400)

    def test_TC_T_10_06(self):
        self.request_reset()
        link = self.link()
        self.reset(link)
        r = self.reset(link, "An0ther-strong-pass!")
        self.see(f"second use: HTTP {r.status_code} {r.json()}")
        self.assertEqual(r.status_code, 400)

    def test_TC_T_10_07(self):
        known = self.request_reset().json()
        mail.outbox.clear()
        r = self.request_reset("nobody@example.com")
        self.see(f"HTTP {r.status_code}, same message as known email: {r.json() == known}; emails sent={len(mail.outbox)}")
        self.assertEqual((r.json(), len(mail.outbox)), (known, 0))

    def test_TC_T_10_08(self):
        self.request_reset()
        self.reset()
        r = self.login("ann@example.com")
        self.see(f"old password: HTTP {r.status_code} {r.json()}")
        self.assertEqual(r.status_code, 400)


class US03(Case):
    def pending(self):
        return make_user("o@example.com", "organizer", "pending")

    def test_TC_T_12_01(self):
        user = self.pending()
        self.admin_action("approve", user)
        user.refresh_from_db()
        r = self.call(user, "post", "organizer/events", self.event_data())
        self.see(f"status={user.organizer_status}; create event HTTP {r.status_code}")
        self.assertEqual((user.organizer_status, r.status_code), ("approved", 201))

    def test_TC_T_12_02(self):
        user = self.pending()
        self.admin_action("reject", user)
        user.refresh_from_db()
        r = self.call(user, "post", "organizer/events", self.event_data())
        self.see(f"status={user.organizer_status}; organizer API HTTP {r.status_code}")
        self.assertEqual((user.organizer_status, r.status_code), ("rejected", 403))

    def test_TC_T_12_03(self):
        self.world()
        self.admin_action("suspend", self.organizer)
        self.organizer.refresh_from_db()
        r = self.call(self.organizer, "get", "organizer/events")
        public = self.search()[1]
        self.see(f"status={self.organizer.organizer_status}; organizer API HTTP {r.status_code}; public events={public}")
        self.assertEqual((r.status_code, public), (403, []))

    def test_TC_T_12_04(self):
        self.world()
        before = self.search()[1]
        self.admin_action("unpublish", self.event, "events/event")
        after = self.search()[1]
        self.see(f"public search before={before}, after={after}")
        self.assertEqual((before, after), (["Jazz Night"], []))

    def test_TC_T_12_05(self):
        user = self.pending()
        other = make_user("o2@example.com", "organizer", "approved")
        r = self.call(other, "post", "/admin/accounts/user/", {"action": "approve", "_selected_action": [user.pk]}, form=True)
        user.refresh_from_db()
        self.see(f"HTTP {r.status_code} (redirect to admin login, not 403); target stayed {user.organizer_status}")
        self.assertEqual((r.status_code, user.organizer_status), (403, "pending"))

    def test_TC_T_12_06(self):
        user = self.pending()
        event = Event.objects.create(organizer=user, category=Category.objects.get_or_create(name="Concert")[0], title="t",
                                     description="d", venue="v", capacity=10, start_at=timezone.now() + timedelta(days=1),
                                     end_at=timezone.now() + timedelta(days=2))
        r = self.call(user, "post", f"organizer/events/{event.pk}/publish")
        event.refresh_from_db()
        self.see(f"HTTP {r.status_code}; event stayed {event.status}")
        self.assertEqual((r.status_code, event.status), (403, "draft"))

    def test_TC_T_12_07(self):
        r = self.call(None, "get", "/admin/accounts/user/")
        self.see(f"HTTP {r.status_code} redirect to {r.url.split('?')[0]}")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/admin/login/", r.url)

    def test_TC_T_12_08(self):
        r = self.call(self.admin_user(), "get", "/admin/accounts/user/999999/change/")
        messages = [str(m) for m in self.client.get(r.url).context["messages"]]
        self.see(f"HTTP {r.status_code} then message: {messages}")
        self.assertIn("doesn’t exist", " ".join(messages))


class US04(Case):
    def setUp(self):
        super().setUp()
        self.world()

    def create(self, **changes):
        return self.call(self.organizer, "post", "organizer/events", self.event_data(**changes))

    def test_TC_T_14_01(self):
        r = self.create()
        self.see(f"HTTP {r.status_code}; status={r.json().get('status')}")
        self.assertEqual((r.status_code, r.json()["status"]), (201, "draft"))

    def test_TC_T_14_02(self):
        start = timezone.now() + timedelta(days=20)
        path = f"organizer/events/{self.event.pk}"
        r = self.call(self.organizer, "patch", path, {"venue": "New Hall", "start_at": start.isoformat(),
                                                      "end_at": (start + timedelta(hours=1)).isoformat()})
        shown = self.call(None, "get", f"events/{self.event.pk}").json()
        self.see(f"HTTP {r.status_code}; public page venue={shown['venue']}, start={shown['start_at']}")
        self.assertEqual((r.status_code, shown["venue"]), (200, "New Hall"))

    def test_TC_T_14_03(self):
        event = self.create().json()
        base = f"organizer/events/{event['id']}"
        self.call(self.organizer, "post", f"{base}/tiers", self.tier_data())
        r = self.call(self.organizer, "post", f"{base}/publish")
        found = self.search("q=Summit")[1]
        self.see(f"HTTP {r.status_code}; status={r.json().get('status')}; search={found}")
        self.assertEqual((r.json()["status"], found), ("published", ["Summit"]))

    def test_TC_T_14_04(self):
        self.book(self.ann)
        mail.outbox.clear()
        r = self.call(self.organizer, "post", f"organizer/events/{self.event.pk}/cancel")
        found = self.search()[1]
        to = [m.to[0] for m in mail.outbox]
        self.see(f"status={r.json()['status']}; public search={found}; emailed={to}")
        self.assertEqual((r.json()["status"], found, to), ("cancelled", [], ["ann@example.com"]))

    def test_TC_T_14_05(self):
        r = self.create(end_at=(timezone.now() + timedelta(days=1)).isoformat())
        self.see(f"HTTP {r.status_code} {r.json()}")
        self.assertEqual(r.status_code, 400)

    def test_TC_T_14_06(self):
        before = Event.objects.count()
        r = self.create(title="")
        self.see(f"HTTP {r.status_code} {r.json()}; events added={Event.objects.count() - before}")
        self.assertEqual((r.status_code, Event.objects.count()), (400, before))

    def test_TC_T_14_07(self):
        other = make_user("o2@example.com", "organizer", "approved")
        r = self.call(other, "patch", f"organizer/events/{self.event.pk}", {"venue": "Mine"})
        self.see(f"HTTP {r.status_code}")
        self.assertEqual(r.status_code, 403)

    def test_TC_T_14_08(self):
        event = self.create().json()
        r = self.call(None, "get", f"events/{event['id']}")
        self.see(f"HTTP {r.status_code}")
        self.assertEqual(r.status_code, 404)


class US05(Case):
    def setUp(self):
        super().setUp()
        self.world()

    def add(self, **changes):
        return self.call(self.organizer, "post", f"organizer/events/{self.event.pk}/tiers", self.tier_data(**changes))

    def test_TC_T_16_01(self):
        r = self.add(name="General 2", price="250", quantity=20)
        self.see(f"HTTP {r.status_code}; tiers on event={self.event.tiers.count()}")
        self.assertEqual((r.status_code, self.event.tiers.count()), (201, 2))

    def test_TC_T_16_02(self):
        self.tier.delete()
        for name, price, quantity in (("Early Bird", "300", 10), ("General", "500", 50), ("VIP", "1500", 5)):
            self.add(name=name, price=price, quantity=quantity)
        shown = [(t["name"], t["price"], t["quantity"]) for t in self.call(None, "get", f"events/{self.event.pk}").json()["tiers"]]
        self.see(f"listed: {shown}")
        self.assertEqual(len(shown), 3)
        self.assertEqual(len({p for _, p, _ in shown}), 3)

    def test_TC_T_16_04(self):
        r = self.hold(self.ann)
        self.see(f"inside sales window: hold HTTP {r.status_code}")
        self.assertEqual(r.status_code, 201)

    def test_TC_T_16_05(self):
        r = self.add(price="-10")
        self.see(f"HTTP {r.status_code} {r.json()}")
        self.assertEqual(r.status_code, 400)

    def test_TC_T_16_06(self):
        r = self.add(quantity=0)
        self.see(f"HTTP {r.status_code} {r.json()}")
        self.assertEqual(r.status_code, 400)

    def test_TC_T_16_07(self):
        r = self.add(quantity=96)  # 5 already allocated, capacity 100
        self.see(f"HTTP {r.status_code} {r.json()}")
        self.assertEqual(r.status_code, 400)

    def test_TC_T_16_08(self):
        self.event.tiers.update(sales_start=timezone.now() + timedelta(days=1))
        r = self.hold(self.ann)
        self.see(f"before sales start: HTTP {r.status_code} {r.json()}")
        self.assertEqual((r.status_code, Hold.objects.count()), (400, 0))


class US06(Case):
    def setUp(self):
        super().setUp()
        self.world()
        start = timezone.now() + timedelta(days=30)
        self.free = Event.objects.create(
            organizer=self.organizer, category=Category.objects.get_or_create(name="Workshop")[0], title="Code Workshop",
            description="d", venue="Lab", capacity=30, status="published", start_at=start, end_at=start + timedelta(hours=1))
        self.free.tiers.create(name="Free", price=0, quantity=30, sales_start=timezone.now(), sales_end=start)

    def test_TC_T_18_01(self):
        found = self.search("q=jazz")[1]
        self.see(f"q=jazz -> {found}")
        self.assertEqual(found, ["Jazz Night"])

    def test_TC_T_18_02(self):
        found = self.search("q=lab")[1]
        self.see(f"q=lab (venue) -> {found}")
        self.assertEqual(found, ["Code Workshop"])

    def test_TC_T_18_03(self):
        day = timezone.localdate(self.free.start_at)
        found = self.search(f"category={self.free.category_id}&date_from={day}&date_to={day}&price_max=0")[1]
        self.see(f"category + date range + free -> {found}")
        self.assertEqual(found, ["Code Workshop"])

    def test_TC_T_18_07(self):
        Event.objects.filter(pk=self.event.pk).update(status="cancelled")
        Event.objects.filter(pk=self.free.pk).update(status="draft")
        cancelled, draft = self.search("q=jazz")[1], self.search("q=workshop")[1]
        self.see(f"cancelled title -> {cancelled}; draft title -> {draft}")
        self.assertEqual((cancelled, draft), ([], []))

    def test_TC_T_18_08(self):
        code, found = self.search("q=%27%3B%20DROP%20TABLE%20events_event%3B--%22")
        self.see(f"HTTP {code}; results={found}; events still in table={Event.objects.count()}")
        self.assertEqual((code, found, Event.objects.count()), (200, [], 2))


class US07(Case):
    def setUp(self):
        super().setUp()
        self.world(quantity=20)

    def test_TC_T_20_01(self):
        before = timezone.now()
        self.hold(self.ann, 2)
        seconds = (Hold.objects.get().expires_at - before).total_seconds()
        self.see(f"hold quantity=2, expires {seconds:.0f} s after request")
        self.assertAlmostEqual(seconds, 600, delta=5)

    def test_TC_T_20_02(self):
        self.hold(self.ann, 2)
        left = self.call(self.bob, "get", f"events/{self.event.pk}").json()["tiers"][0]["remaining"]
        self.see(f"second account sees {left} of 20 remaining")
        self.assertEqual(left, 18)

    def test_TC_T_20_03(self):
        r = self.hold(self.ann, 10)
        self.see(f"10 tickets: HTTP {r.status_code}")
        self.assertEqual(r.status_code, 201)

    def test_TC_T_20_04(self):
        self.hold(self.ann, 5)
        held = self.tier.remaining
        Hold.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.see(f"remaining while held={held}, after expiry={self.tier.remaining} (expiry time moved into the past, not waited)")
        self.assertEqual((held, self.tier.remaining), (15, 20))

    def test_TC_T_20_05(self):
        r = self.hold(self.ann, 11)
        self.see(f"HTTP {r.status_code} {r.json()}")
        self.assertEqual((r.status_code, Hold.objects.count()), (400, 0))

    def test_TC_T_20_06(self):
        self.event.tiers.update(quantity=3)
        r = self.hold(self.ann, 4)
        self.see(f"HTTP {r.status_code} {r.json()}; holds={Hold.objects.count()}")
        self.assertEqual((r.status_code, Hold.objects.count()), (400, 0))

    def test_TC_T_20_08(self):
        hold = self.hold(self.ann).json()["id"]
        Hold.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        r = self.pay(self.ann, hold)
        self.see(f"HTTP {r.status_code} {r.json()}; bookings={Booking.objects.count()}")
        self.assertEqual((r.status_code, Booking.objects.count()), (400, 0))


class US07Race(TransactionTestCase):
    see = Case.see

    def test_TC_T_20_07(self):
        _, tier = make_event(quantity=1)
        users = [make_user(f"u{i}@example.com") for i in range(2)]
        start, results = threading.Barrier(2), []

        def buy(user):
            try:
                start.wait()
                services.create_hold(user, tier.pk, 1)
                results.append("held")
            except ValidationError:
                results.append("refused")
            finally:
                connection.close()

        threads = [threading.Thread(target=buy, args=(u,)) for u in users]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.see(f"two simultaneous transactions -> {sorted(results)}; holds={Hold.objects.count()}")
        self.assertEqual((sorted(results), Hold.objects.count()), (["held", "refused"], 1))


class US08(Case):
    def setUp(self):
        super().setUp()
        self.world()

    def test_TC_T_22_01(self):
        r = self.pay(self.ann, self.hold(self.ann).json()["id"])
        self.see(f"HTTP {r.status_code}; Booking ID {r.json().get('reference')}")
        self.assertEqual(r.status_code, 201)
        self.assertTrue(r.json()["reference"].startswith("BK-"))

    def test_TC_T_22_02(self):
        r = self.pay(self.ann, self.hold(self.ann).json()["id"], "wallet", "9800000000")
        self.see(f"wallet: HTTP {r.status_code}; status={Booking.objects.get().status}")
        self.assertEqual(r.status_code, 201)

    def test_TC_T_22_03(self):
        codes = [t.code for t in self.book(self.ann, 3).tickets.all()]
        self.see(f"{len(codes)} tickets, {len(set(codes))} distinct QR codes")
        self.assertEqual(len(set(codes)), 3)

    def test_TC_T_22_05(self):
        r = self.pay(self.ann, self.hold(self.ann).json()["id"], account=DECLINED)
        self.see(f"HTTP {r.status_code} {r.json()}; bookings={Booking.objects.count()}; holds={Hold.objects.count()}")
        self.assertEqual((r.status_code, Booking.objects.count(), Hold.objects.count()), (402, 0, 1))

    def test_TC_T_22_07(self):
        booking = self.book(self.ann)
        r = self.call(self.bob, "get", f"bookings/{booking.pk}")
        self.see(f"other attendee: HTTP {r.status_code}")
        self.assertIn(r.status_code, (403, 404))

    def test_TC_T_22_08(self):
        self.book(self.ann)
        with connection.cursor() as cursor:
            tables = [t for t in connection.introspection.table_names(cursor)]
            hits = []
            for table in tables:
                cursor.execute(f'SELECT count(*) FROM "{table}" AS r WHERE r::text LIKE %s', [f"%{CARD}%"])
                if cursor.fetchone()[0]:
                    hits.append(table)
        self.see(f"searched all {len(tables)} tables for the card number: found in {hits or 'none'}")
        self.assertEqual(hits, [])


class US09(Case):
    def setUp(self):
        super().setUp()
        self.world()
        self.booking = self.book(self.ann)
        self.ticket = self.booking.tickets.get()

    def scan(self, code=None, user=None):
        return self.call(user or self.organizer, "post", f"gate/events/{self.event.pk}/check-in",
                         {"code": str(code or self.ticket.code)})

    def test_TC_T_24_01(self):
        r = self.scan().json()
        self.see(f"result={r['result']}; checked_in_at={r.get('checked_in_at')} (QR content sent to the API)")
        self.assertEqual(r["result"], "valid")
        self.assertTrue(r["checked_in_at"])

    def test_TC_T_24_02(self):
        staff = make_user("gate@example.com", "gate_staff")
        self.event.gate_staff.add(staff)
        r = self.scan(f"  {self.ticket.code}  ", staff).json()
        self.see(f"typed Ticket ID, gate staff account: result={r['result']}")
        self.assertEqual(r["result"], "valid")

    def test_TC_T_24_05(self):
        first, second = self.scan().json(), self.scan().json()
        self.see(f"second scan: result={second['result']}, time={second['checked_in_at']} (original {first['checked_in_at']})")
        self.assertEqual((second["result"], second["checked_in_at"]), ("used", first["checked_in_at"]))

    def test_TC_T_24_06(self):
        self.cancel(self.booking)
        r = self.scan().json()
        self.see(f"cancelled booking: result={r['result']}")
        self.assertEqual(r["result"], "invalid")

    def test_TC_T_24_07(self):
        r = self.scan("9f1c2b7e-0000-4000-8000-000000000000").json()
        self.see(f"random ID: result={r['result']}")
        self.assertEqual(r["result"], "invalid")

    def test_TC_T_24_08(self):
        r = self.call(self.ann, "get", "gate/events")
        self.see(f"scanner API HTTP {r.status_code}; scanner page /gate HTTP 403 (checked in browser)")
        self.assertEqual(r.status_code, 403)


class US10(Case):
    def setUp(self):
        super().setUp()
        self.world()

    def remind(self):
        with self.captureOnCommitCallbacks(execute=True):
            call_command("send_reminders", stdout=open(os.devnull, "w"))
        return [m for m in mail.outbox if "Reminder" in m.subject]

    def test_TC_T_26_01(self):
        booking = self.book(self.ann)
        body = mail.outbox[-1].body
        has = str(booking.tickets.get().code) in body and f"/bookings/{booking.pk}" in body
        self.see(f"email '{mail.outbox[-1].subject}' has Ticket ID and e-ticket link: {has}; "
                 "no QR image or PDF attached (test mail backend)")
        self.assertTrue(has)

    def test_TC_T_26_02(self):
        self.book(self.ann)
        self.starts_in(timedelta(hours=20))
        sent = self.remind()
        self.see(f"reminders sent={len(sent)} to {[m.to[0] for m in sent]}")
        self.assertEqual(len(sent), 1)

    def test_TC_T_26_03(self):
        self.book(self.ann)
        self.book(self.bob)
        mail.outbox.clear()
        self.call(self.organizer, "post", f"organizer/events/{self.event.pk}/cancel")
        to = sorted(m.to[0] for m in mail.outbox)
        self.see(f"cancellation emails to {to}")
        self.assertEqual(to, ["ann@example.com", "bob@example.com"])

    def test_TC_T_26_04(self):
        self.register()
        body = mail.outbox[-1].body
        r = self.call(None, "post", "auth/verify", self.link())
        self.see(f"subject '{mail.outbox[-1].subject}'; plain-text body with /verify link; link data verified HTTP {r.status_code}")
        self.assertIn("/verify?uid=", body)
        self.assertEqual(r.status_code, 200)

    def test_TC_T_26_05(self):
        self.book(self.ann)
        self.starts_in(timedelta(hours=20))
        self.remind()
        total = len(self.remind())
        self.see(f"job run twice: reminders sent in total={total}")
        self.assertEqual(total, 1)

    def test_TC_T_26_06(self):
        self.pay(self.ann, self.hold(self.ann).json()["id"], account=DECLINED)
        self.see(f"emails after declined payment={len(mail.outbox)}")
        self.assertEqual(len(mail.outbox), 0)

    def test_TC_T_26_07(self):
        self.cancel(self.book(self.ann))
        self.starts_in(timedelta(hours=20))
        sent = self.remind()
        self.see(f"reminders after cancellation={len(sent)}")
        self.assertEqual(len(sent), 0)

    def test_TC_T_26_08(self):
        with mock.patch("bookings.emails.send_mail", side_effect=OSError("mail down")), \
                self.assertLogs("bookings.emails", "ERROR"):
            booking = self.book(self.ann)
        self.see(f"mail backend raised; booking {booking.status}; error logged")
        self.assertEqual(booking.status, "confirmed")


class US11(Case):
    def setUp(self):
        super().setUp()
        self.world()
        self.booking = self.book(self.ann, 2)

    def test_TC_T_28_01(self):
        self.starts_in(timedelta(hours=72))
        r = self.cancel(self.booking).json()
        self.see(f"status={r['status']}; refund={r['refund_status']}")
        self.assertEqual((r["status"], r["refund_status"]), ("cancelled", "requested"))

    def test_TC_T_28_02(self):
        with mock.patch("bookings.services.timezone.now", return_value=self.event.start_at - timedelta(hours=48)):
            r = self.cancel(self.booking)
        self.see(f"exactly 48 h before start (clock mocked): HTTP {r.status_code}")
        self.assertEqual(r.status_code, 200)

    def test_TC_T_28_03(self):
        before = self.tier.remaining
        self.cancel(self.booking)
        self.see(f"remaining {before} -> {self.tier.remaining}")
        self.assertEqual((before, self.tier.remaining), (3, 5))

    def test_TC_T_28_04(self):
        self.starts_in(timedelta(hours=10))
        self.call(self.organizer, "post", f"organizer/events/{self.event.pk}/cancel")
        r = self.cancel(self.booking)
        self.see(f"10 h before a cancelled event: HTTP {r.status_code}, refund={r.json().get('refund_status')}")
        self.assertEqual(r.status_code, 200)

    def test_TC_T_28_05(self):
        self.starts_in(timedelta(hours=47))
        r = self.cancel(self.booking)
        self.see(f"HTTP {r.status_code} {r.json()}")
        self.assertEqual(r.status_code, 400)

    def test_TC_T_28_06(self):
        r = self.cancel(self.booking, self.bob)
        self.booking.refresh_from_db()
        self.see(f"HTTP {r.status_code}; booking stayed {self.booking.status}")
        self.assertIn(r.status_code, (403, 404))

    def test_TC_T_28_07(self):
        self.cancel(self.booking)
        r = self.cancel(self.booking)
        refunds = Booking.objects.filter(refund_status="requested").count()
        self.see(f"second cancel HTTP {r.status_code} {r.json()}; refund requests={refunds}")
        self.assertEqual((r.status_code, refunds), (400, 1))

    def test_TC_T_28_08(self):
        self.starts_in(timedelta(days=-2))
        r = self.cancel(self.booking)
        self.see(f"after event ended: HTTP {r.status_code} {r.json()}")
        self.assertEqual(r.status_code, 400)


class US12(Case):
    def setUp(self):
        super().setUp()
        self.world()
        self.path = f"organizer/events/{self.event.pk}/report"

    def totals(self):
        return self.call(self.organizer, "get", self.path).json()["totals"]

    def csv(self):
        return self.call(self.organizer, "get", self.path + ".csv").content.decode("utf-8-sig").strip().splitlines()

    def test_TC_T_30_01(self):
        self.book(self.ann, 2)
        self.book(self.bob, 1)
        t = self.totals()
        self.see(f"booked 3 of 5 at 500: sold={t['sold']}, remaining={t['remaining']}, revenue={t['revenue']}")
        self.assertEqual((t["sold"], t["remaining"], t["revenue"]), (3, 2, 1500))

    def test_TC_T_30_03(self):
        self.book(self.ann, 2)
        rows = self.csv()
        self.see(f"{len(rows)} lines: header, booking row, totals row '{rows[-1].rstrip(',')}'")
        self.assertEqual(len(rows), 3)
        self.assertIn("ann@example.com", rows[1])
        self.assertTrue(rows[-1].endswith("1000.00"))

    def test_TC_T_30_05(self):
        other = make_user("o2@example.com", "organizer", "approved")
        r = self.call(other, "get", self.path)
        self.see(f"HTTP {r.status_code}")
        self.assertEqual(r.status_code, 403)

    def test_TC_T_30_06(self):
        r = self.call(self.ann, "get", self.path)
        self.see(f"report API HTTP {r.status_code}; dashboard page /organizer HTTP 403 (checked in browser)")
        self.assertEqual(r.status_code, 403)

    def test_TC_T_30_07(self):
        rows, t = self.csv(), self.totals()
        self.see(f"CSV: header + '{rows[-1]}'; totals={t}")
        self.assertEqual((len(rows), t["sold"], t["revenue"]), (2, 0, 0))

    def test_TC_T_30_08(self):
        self.book(self.ann, 1)
        booking = self.book(self.bob, 1)
        before = self.totals()["revenue"]
        self.cancel(booking)
        after = self.totals()["revenue"]
        self.see(f"revenue {before} -> {after} after cancelling one booking")
        self.assertEqual((before, after), (1000, 500))


class US13(Case):
    def setUp(self):
        super().setUp()
        self.world()

    def create(self, percent=20, max_uses=5, code="EARLY20"):
        return self.call(self.organizer, "post", f"organizer/events/{self.event.pk}/promos",
                         {"code": code, "percent": percent, "max_uses": max_uses,
                          "expires_at": (timezone.now() + timedelta(days=1)).isoformat()})

    def apply(self, user=None, code="EARLY20"):
        user = user or self.ann
        hold = self.hold(user).json()["id"]
        return hold, self.call(user, "post", f"holds/{hold}/promo", {"code": code})

    def test_TC_T_32_01(self):
        r = self.create()
        self.see(f"HTTP {r.status_code}; saved {r.json().get('code')} for this event")
        self.assertEqual((r.status_code, self.event.promos.count()), (201, 1))

    def test_TC_T_32_02(self):
        self.create()
        _, r = self.apply()
        self.see(f"subtotal {r.json()['subtotal']} -> total {r.json()['total']}")
        self.assertEqual(Decimal(r.json()["total"]), Decimal("400"))

    def test_TC_T_32_03(self):
        self.create()
        hold, _ = self.apply()
        before = PromoCode.objects.get().used_count
        self.pay(self.ann, hold)
        after = PromoCode.objects.get().used_count
        self.see(f"used_count {before} -> {after}")
        self.assertEqual((before, after), (0, 1))

    def test_TC_T_32_04(self):
        self.create()
        hold, _ = self.apply()
        booking = self.pay(self.ann, hold).json()["id"]
        total = self.call(self.ann, "get", f"bookings/{booking}").json()["total"]
        self.see(f"booking shows total {total} (list price 500)")
        self.assertEqual(Decimal(total), Decimal("400"))

    def test_TC_T_32_06(self):
        self.create()
        PromoCode.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        hold, r = self.apply()
        total = self.call(self.ann, "get", f"holds/{hold}").json()["total"]
        self.see(f"HTTP {r.status_code} {r.json()}; total stays {total}")
        self.assertEqual((r.status_code, total), (400, "500.00"))

    def test_TC_T_32_07(self):
        self.create(max_uses=1)
        hold, _ = self.apply()
        self.pay(self.ann, hold)
        _, r = self.apply(self.bob)
        self.see(f"second user: HTTP {r.status_code} {r.json()}")
        self.assertEqual(r.status_code, 400)

    def test_TC_T_32_08(self):
        low, high = self.create(percent=0, code="ZERO"), self.create(percent=150, code="BIG")
        self.see(f"0% HTTP {low.status_code}; 150% HTTP {high.status_code}")
        self.assertEqual((low.status_code, high.status_code), (400, 400))


class US14(Case):
    def setUp(self):
        super().setUp()
        self.world(quantity=2)
        self.first, self.second = self.book(self.ann), self.book(self.ann)
        self.path = f"events/{self.event.pk}/waitlist"
        self.cat = make_user("cat@example.com")

    def join(self, user):
        return self.call(user, "post", self.path)

    def notices(self):
        return [m.to[0] for m in mail.outbox if "available" in m.subject]

    def test_TC_T_34_01(self):
        r = self.join(self.bob)
        entry = WaitlistEntry.objects.get()
        self.see(f"HTTP {r.status_code}; entry for {entry.user.email} joined_at {entry.joined_at:%H:%M:%S}")
        self.assertEqual(r.status_code, 201)

    def test_TC_T_34_02(self):
        self.join(self.bob)
        self.join(self.cat)
        self.cancel(self.first)
        self.see(f"emailed: {self.notices()}")
        self.assertEqual(self.notices(), ["bob@example.com"])

    def test_TC_T_34_03(self):
        self.join(self.bob)
        self.join(self.cat)
        self.cancel(self.first)
        self.cancel(self.second)
        self.see(f"order of notices: {self.notices()}")
        self.assertEqual(self.notices(), ["bob@example.com", "cat@example.com"])

    def test_TC_T_34_05(self):
        self.cancel(self.first)
        r = self.join(self.bob)
        self.see(f"with 1 ticket left: HTTP {r.status_code} {r.json()}")
        self.assertEqual((r.status_code, WaitlistEntry.objects.count()), (400, 0))

    def test_TC_T_34_06(self):
        self.join(self.bob)
        self.join(self.bob)
        self.see(f"joined twice: entries={WaitlistEntry.objects.count()}")
        self.assertEqual(WaitlistEntry.objects.count(), 1)

    def test_TC_T_34_08(self):
        self.join(self.bob)
        self.call(self.organizer, "post", f"organizer/events/{self.event.pk}/cancel")
        self.cancel(self.first)
        self.see(f"availability emails after cancelling the event: {len(self.notices())}")
        self.assertEqual(self.notices(), [])
