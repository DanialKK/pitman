from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.core.models import KennelSettings


class LoginPageTests(TestCase):
    def test_anonymous_get_shows_saved_kennel_name(self):
        ks = KennelSettings.load()
        ks.name = "کنل آزمایشی تست"
        ks.save()
        r = self.client.get(reverse("accounts:login"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "سیستم مدیریت")
        self.assertContains(r, "کنل آزمایشی تست")
        self.assertNotContains(r, "شجره‌نامه")
        self.assertNotContains(r, "پیت من")

    def test_login_logic_is_unchanged(self):
        User.objects.create_user(username="u1", password="pw-12345-x")
        bad = self.client.post(reverse("accounts:login"), {"username": "u1", "password": "wrong"})
        self.assertContains(bad, "نام کاربری یا گذرواژه درست نیست.")
        ok = self.client.post(reverse("accounts:login"), {"username": "u1", "password": "pw-12345-x"})
        self.assertEqual(ok.status_code, 302)
        self.assertIn("_auth_user_id", self.client.session)
