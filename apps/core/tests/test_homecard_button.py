from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.core.models import HomeCard


def card(**kw):
    return HomeCard(title="مشاوره", text="متن", **kw)


class HomeCardButtonModelTests(TestCase):
    def test_optional_and_blank_by_default(self):
        c = card()
        c.full_clean()
        self.assertEqual((c.button_label, c.button_url), ("", ""))

    def test_both_or_none(self):
        with self.assertRaises(ValidationError) as cm:
            card(button_label="تماس").full_clean()
        self.assertIn("button_url", cm.exception.message_dict)
        with self.assertRaises(ValidationError) as cm:
            card(button_url="/contact/").full_clean()
        self.assertIn("button_label", cm.exception.message_dict)
        card(button_label="تماس", button_url="/contact/").full_clean()

    def test_url_must_start_with_slash_or_https(self):
        for ok in ("/contact/", "/our-dogs/", "https://example.com/x"):
            card(button_label="دکمه", button_url=ok).full_clean()
        for bad in ("http://example.com", "javascript:alert(1)", "contact/", "//evil.com", "/\\evil.com", "tel:0912"):
            with self.assertRaises(ValidationError, msg=bad) as cm:
                card(button_label="دکمه", button_url=bad).full_clean()
            self.assertIn("button_url", cm.exception.message_dict, bad)

    def test_field_sizes(self):
        self.assertEqual(HomeCard._meta.get_field("button_label").max_length, 60)
        self.assertEqual(HomeCard._meta.get_field("button_url").max_length, 500)


class HomeCardButtonPanelTests(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_user("a", password="pw", role="admin"))

    def test_form_shows_fields_and_saves_them(self):
        page = self.client.get(reverse("core:card_create"))
        self.assertContains(page, 'name="button_label"')
        self.assertContains(page, 'name="button_url"')
        r = self.client.post(reverse("core:card_create"), {
            "title": "مشاوره", "text": "متن", "button_label": "تماس بگیرید", "button_url": "/contact/",
            "sort_order": 0, "is_active": "on"})
        self.assertEqual(r.status_code, 302, r.context["form"].errors if r.context else "")
        c = HomeCard.objects.get()
        self.assertEqual((c.button_label, c.button_url), ("تماس بگیرید", "/contact/"))

    def test_form_errors(self):
        base = {"title": "x", "text": "y", "sort_order": 0, "is_active": "on"}
        r = self.client.post(reverse("core:card_create"), {**base, "button_label": "فقط نوشته"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("button_url", r.context["form"].errors)
        r = self.client.post(reverse("core:card_create"), {**base, "button_label": "x", "button_url": "ftp://a"})
        self.assertIn("button_url", r.context["form"].errors)
        self.assertFalse(HomeCard.objects.exists())

    def test_update_can_clear_both(self):
        c = HomeCard.objects.create(title="x", text="y", button_label="a", button_url="/a/")
        r = self.client.post(reverse("core:card_update", args=[c.pk]),
                             {"title": "x", "text": "y", "sort_order": 0, "is_active": "on"})
        self.assertEqual(r.status_code, 302)
        c.refresh_from_db()
        self.assertEqual((c.button_label, c.button_url), ("", ""))
