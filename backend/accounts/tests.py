import re
from datetime import timedelta

from django.core import mail
from django.core.cache import cache
from django.test import Client, TestCase

from .models import User

PASSWORD = "s3cure-pass-123"


class AuthTests(TestCase):
    def setUp(self):
        cache.clear()  # reset throttle counters

    def post(self, path, data):
        return self.client.post(f"/api/auth/{path}", data, content_type="application/json")

    def register(self, email="a@example.com", **extra):
        return self.post("register", {"name": "A", "email": email, "password": PASSWORD, **extra})

    def link(self):
        uid, token = re.search(r"uid=([\w-]+)&token=([\w-]+)", mail.outbox[-1].body).groups()
        return {"uid": uid, "token": token}

    def test_user_defaults(self):
        user = User.objects.create_user("A@Example.com", PASSWORD)
        self.assertEqual((user.email, user.role), ("a@example.com", User.Role.ATTENDEE))
        self.assertTrue(user.password.startswith("argon2"))
        self.assertEqual(User.objects.get_by_natural_key("A@EXAMPLE.COM"), user)

    def test_register_verify_login(self):
        self.assertEqual(self.register().status_code, 201)
        login = {"email": "a@example.com", "password": PASSWORD}
        self.assertIn("Verify your email", self.post("login", login).json()["detail"])
        self.assertEqual(self.post("verify", self.link()).status_code, 200)
        self.assertEqual(self.post("login", login).status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me").json()["user"]["role"], "attendee")

    def test_duplicate_email_and_weak_password(self):
        self.register()
        self.assertEqual(self.register("A@EXAMPLE.COM").status_code, 400)
        weak = {"name": "B", "email": "b@example.com", "password": "123"}
        self.assertEqual(self.post("register", weak).status_code, 400)
        self.assertEqual(User.objects.count(), 1)

    def test_cannot_register_as_admin(self):
        self.assertEqual(self.register(role="admin").status_code, 400)

    def test_verify_link_cannot_revive_disabled_account(self):
        self.register()
        link = self.link()
        self.post("verify", link)
        User.objects.update(is_active=False)
        self.assertEqual(self.post("verify", link).status_code, 400)

    def test_password_reset_token_is_single_use(self):
        User.objects.create_user("a@example.com", PASSWORD)
        self.post("password-reset", {"email": "a@example.com"})
        data = {**self.link(), "password": "another-s3cure-pass"}
        self.assertEqual(self.post("password-reset/confirm", data).status_code, 200)
        self.assertEqual(self.post("password-reset/confirm", data).status_code, 400)
        self.assertEqual(self.post("login", {"email": "a@example.com", "password": PASSWORD}).status_code, 400)
        self.assertEqual(self.post("login", {"email": "a@example.com", "password": "another-s3cure-pass"}).status_code, 200)

    def test_expired_reset_token(self):
        User.objects.create_user("a@example.com", PASSWORD)
        self.post("password-reset", {"email": "a@example.com"})
        with self.settings(PASSWORD_RESET_TIMEOUT=timedelta(seconds=-1).total_seconds()):
            data = {**self.link(), "password": "another-s3cure-pass"}
            self.assertEqual(self.post("password-reset/confirm", data).status_code, 400)

    def test_reset_for_unknown_email_sends_nothing(self):
        self.assertEqual(self.post("password-reset", {"email": "nobody@example.com"}).status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

    def test_login_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        response = client.post("/api/auth/login", {}, content_type="application/json")
        self.assertEqual(response.status_code, 403)

    def test_health_is_public(self):
        self.assertEqual(self.client.get("/api/health").json(), {"status": "ok"})
