import tempfile
from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone

from accounts.models import User

from .models import Category, Event

GIF = b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff!\xf9\x04\x01\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"


class EventTests(TestCase):
    def setUp(self):
        self.organizer = self.user("org@example.com", "organizer", "approved")
        self.category = Category.objects.get(name="Concert")
        self.start = timezone.now() + timedelta(days=10)

    def user(self, email, role="attendee", status=""):
        return User.objects.create_user(email, "s3cure-pass-123", role=role, organizer_status=status)

    def api(self, method, path, data=None):
        return getattr(self.client, method)(f"/api/{path}", data, content_type="application/json")

    def event_data(self, **extra):
        return {"title": "Jazz Night", "description": "Live jazz", "category": self.category.pk, "venue": "City Hall",
                "start_at": self.start.isoformat(), "end_at": (self.start + timedelta(hours=3)).isoformat(),
                "capacity": 100, **extra}

    def tier_data(self, **extra):
        return {"name": "General", "price": "500.00", "quantity": 80,
                "sales_start": timezone.now().isoformat(), "sales_end": self.start.isoformat(), **extra}

    def create_event(self, publish=False):
        self.client.force_login(self.organizer)
        event_id = self.api("post", "organizer/events", self.event_data()).json()["id"]
        if publish:
            self.api("post", f"organizer/events/{event_id}/tiers", self.tier_data())
            self.assertEqual(self.api("post", f"organizer/events/{event_id}/publish").status_code, 200)
        return event_id

    def search(self, query=""):
        return [e["title"] for e in self.client.get(f"/api/events?{query}").json()]

    def test_only_published_events_are_public(self):
        event_id = self.create_event()
        self.assertEqual(self.search(), [])
        self.assertEqual(self.client.get(f"/api/events/{event_id}").status_code, 404)
        self.api("post", f"organizer/events/{event_id}/tiers", self.tier_data())
        self.api("post", f"organizer/events/{event_id}/publish")
        self.assertEqual(self.search(), ["Jazz Night"])
        self.api("post", f"organizer/events/{event_id}/cancel")
        self.assertEqual(self.search(), [])

    def test_publish_needs_a_tier(self):
        event_id = self.create_event()
        self.assertEqual(self.api("post", f"organizer/events/{event_id}/publish").status_code, 400)

    def test_end_before_start_rejected(self):
        self.client.force_login(self.organizer)
        data = self.event_data(end_at=(self.start - timedelta(hours=1)).isoformat())
        self.assertEqual(self.api("post", "organizer/events", data).status_code, 400)

    def test_tier_rules(self):
        path = f"organizer/events/{self.create_event()}/tiers"
        for bad in ({"price": "-10"}, {"quantity": 0}, {"quantity": 101}):
            self.assertEqual(self.api("post", path, self.tier_data(**bad)).status_code, 400, bad)
        self.assertEqual(self.api("post", path, self.tier_data(price="0")).status_code, 201)
        self.assertEqual(self.api("post", path, self.tier_data(quantity=21)).status_code, 400)

    def test_unapproved_and_other_organizers_are_forbidden(self):
        event_id = self.create_event()
        for user in (self.user("a@example.com"), self.user("p@example.com", "organizer", "pending"),
                     self.user("s@example.com", "organizer", "suspended")):
            self.client.force_login(user)
            self.assertEqual(self.api("get", "organizer/events").status_code, 403, user)
        self.client.force_login(self.user("b@example.com", "organizer", "approved"))
        self.assertEqual(self.api("patch", f"organizer/events/{event_id}", {"venue": "X"}).status_code, 403)

    def test_suspending_organizer_hides_events(self):
        self.create_event(publish=True)
        User.objects.filter(pk=self.organizer.pk).update(organizer_status="suspended")
        self.assertEqual(self.search(), [])

    def test_ended_event_is_completed_and_hidden(self):
        event_id = self.create_event(publish=True)
        Event.objects.update(start_at=timezone.now() - timedelta(days=2), end_at=timezone.now() - timedelta(days=1))
        self.assertEqual(self.search(), [])
        self.assertEqual(self.api("get", f"organizer/events/{event_id}").json()["status"], "completed")

    def test_search_and_filters(self):
        self.create_event(publish=True)
        day = timezone.localtime(self.start).date()
        for hit in ("q=jazz", "q=city", f"category={self.category.pk}", f"date_from={day}&date_to={day}",
                    "price_min=400&price_max=600"):
            self.assertEqual(self.search(hit), ["Jazz Night"], hit)
        for miss in ("q=opera", "price_max=0", f"date_from={day + timedelta(days=1)}", "q=' OR 1=1 --"):
            self.assertEqual(self.search(miss), [], miss)
        self.assertEqual(self.client.get("/api/events?date_from=2027-02-01&date_to=2027-01-01").status_code, 400)

    def test_banner_upload(self):
        self.client.force_login(self.organizer)
        data = self.event_data()
        for name, content, expected in (("a.gif", GIF, 201), ("evil.gif", b"<script>alert(1)</script>", 400)):
            with tempfile.TemporaryDirectory() as media, self.settings(MEDIA_ROOT=media):
                response = self.client.post("/api/organizer/events", {**data, "banner": SimpleUploadedFile(name, content)})
                self.assertEqual(response.status_code, expected, name)
                if expected == 201:
                    self.assertTrue(response.json()["banner"].startswith("/media/banners/"))
