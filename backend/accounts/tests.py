from django.test import TestCase

from .models import User


class ScaffoldTests(TestCase):
    def test_user_defaults(self):
        user = User.objects.create_user("A@Example.com", "s3cure-pass-123")
        self.assertEqual(user.email, "a@example.com")
        self.assertEqual(user.role, User.Role.ATTENDEE)
        self.assertTrue(user.password.startswith("argon2"))
        self.assertEqual(User.objects.get_by_natural_key("A@EXAMPLE.COM"), user)

    def test_health_is_public(self):
        self.assertEqual(self.client.get("/api/health").json(), {"status": "ok"})
