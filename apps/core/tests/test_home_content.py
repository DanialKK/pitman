import os

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.core.models import HomeCard, HomeCounter, KennelSettings

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


class HomePageTests(TestCase):
    def test_public_home_is_accessible_without_login(self):
        r = self.client.get(reverse("core:home"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(reverse("core:home"), "/")
        self.assertContains(r, "پیت من")
        self.assertNotContains(r, reverse("accounts:login"))  # هدر عمومی لینک ورود ندارد

    def test_descriptions_counters_cards_are_rendered_in_order(self):
        ks = KennelSettings.load()
        ks.short_description, ks.full_description = "توضیح کوتاه ما", "درباره ما\nخط دوم"
        ks.save()
        HomeCounter.objects.create(title="مربی‌ها", number=8, sort_order=2)
        HomeCounter.objects.create(title="سگ‌ها", number=1200, suffix="+", sort_order=1)
        HomeCard.objects.create(title="مشاوره", text="متن ۲", sort_order=2)
        HomeCard.objects.create(title="داگ واکر", text="متن ۱", sort_order=1, image_url="https://x.test/a.jpg")
        r = self.client.get(reverse("core:home"))
        self.assertContains(r, "توضیح کوتاه ما")
        self.assertContains(r, "خط دوم")
        self.assertContains(r, 'name="description" content="توضیح کوتاه ما"')
        self.assertEqual([c.title for c in r.context["counters"]], ["سگ‌ها", "مربی‌ها"])
        self.assertEqual([c.title for c in r.context["cards"]], ["داگ واکر", "مشاوره"])
        self.assertContains(r, "۱,۲۰۰")  # جداکنندهٔ هزارگان
        self.assertContains(r, 'data-count="1200"')
        self.assertContains(r, "https://x.test/a.jpg")

    def test_inactive_items_hidden_and_empty_sections_not_rendered(self):
        r = self.client.get(reverse("core:home"))
        self.assertNotContains(r, 'aria-label="آمار"')
        self.assertNotContains(r, 'aria-label="خدمات"')
        self.assertNotContains(r, "دربارهٔ")
        HomeCounter.objects.create(title="پنهان", number=1, is_active=False)
        HomeCard.objects.create(title="پنهان کارت", text="x", is_active=False)
        r = self.client.get(reverse("core:home"))
        self.assertNotContains(r, "پنهان")

    def test_text_is_escaped(self):
        HomeCard.objects.create(title="<script>alert(1)</script>", text="<b>x</b>")
        r = self.client.get(reverse("core:home"))
        self.assertNotContains(r, "<script>alert(1)</script>")

    def test_dashboard_moved_and_requires_login(self):
        self.assertEqual(reverse("core:dashboard"), "/dashboard/")
        r = self.client.get(reverse("core:dashboard"))
        self.assertEqual(r.status_code, 302)
        user = User.objects.create_user("u", password="pw", role="viewer")
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("core:dashboard")).status_code, 200)
        self.assertNotContains(self.client.get(reverse("core:home")), "ورود به پنل")  # هدر عمومی دیگر دکمهٔ پنل ندارد

    def test_login_redirects_to_dashboard_and_logout_to_home(self):
        User.objects.create_user("u", password="pw", role="viewer")
        r = self.client.post(reverse("accounts:login"), {"username": "u", "password": "pw"})
        self.assertRedirects(r, reverse("core:dashboard"), fetch_redirect_response=False)
        r = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(r, reverse("core:home"), fetch_redirect_response=False)


class SettingsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.editor = User.objects.create_user("e", password="pw", role="editor")
        cls.admin = User.objects.create_user("a", password="pw", role="admin")

    def test_only_admin_manages_settings_cards_and_counters(self):
        urls = [reverse("core:settings"), reverse("core:card_create"), reverse("core:counter_create")]
        self.client.force_login(self.editor)
        for u in urls:
            self.assertEqual(self.client.get(u).status_code, 403, u)
        self.client.force_login(self.admin)
        for u in urls:
            self.assertEqual(self.client.get(u).status_code, 200, u)

    def test_short_and_full_description_saved(self):
        from apps.blog.models import Media

        self.client.force_login(self.admin)
        about = Media.objects.create(external_url="https://x.test/p.webp", kind="image")
        r = self.client.post(reverse("core:settings"), {
            "name": "پیت من", "name_en": "Pit Man", "short_description": "کوتاه", "full_description": "کامل\nچندخطی",
            "about_title": "دربارهٔ ما", "phone": "021", "address": "تهران", "default_generations": 4,
            "about_image": about.pk,
        })
        self.assertRedirects(r, reverse("core:settings"), fetch_redirect_response=False)
        ks = KennelSettings.load()
        self.assertEqual((ks.short_description, ks.full_description), ("کوتاه", "کامل\nچندخطی"))

    def test_short_description_length_limit(self):
        self.client.force_login(self.admin)
        r = self.client.post(reverse("core:settings"), {
            "name": "پیت من", "about_title": "دربارهٔ ما", "short_description": "ا" * 301, "default_generations": 4})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(KennelSettings.load().short_description, "")

    def test_counter_crud_and_validation(self):
        self.client.force_login(self.admin)
        r = self.client.post(reverse("core:counter_create"), {"title": "سگ‌ها", "number": 120, "suffix": "+", "sort_order": 0, "is_active": "on"})
        self.assertRedirects(r, reverse("core:settings"), fetch_redirect_response=False)
        c = HomeCounter.objects.get()
        self.assertEqual((c.number, c.suffix), (120, "+"))
        self.assertEqual(self.client.post(reverse("core:counter_create"), {"title": "منفی", "number": -5}).status_code, 200)
        self.assertEqual(HomeCounter.objects.count(), 1)
        self.client.post(reverse("core:counter_update", args=[c.pk]), {"title": "سگ‌ها", "number": 150, "suffix": "+", "sort_order": 1})
        c.refresh_from_db()
        self.assertEqual((c.number, c.is_active), (150, False))  # چک‌باکس خاموش = مخفی
        self.client.post(reverse("core:counter_delete", args=[c.pk]))
        self.assertFalse(HomeCounter.objects.exists())

    def test_card_with_image_link_and_with_upload(self):
        self.client.force_login(self.admin)
        r = self.client.post(reverse("core:card_create"), {
            "title": "مشاوره", "text": "متن", "image_url": "https://x.test/a.jpg", "sort_order": 0, "is_active": "on"})
        self.assertEqual(r.status_code, 302)
        r = self.client.post(reverse("core:card_create"), {
            "title": "داگ واکر", "text": "متن", "sort_order": 1, "is_active": "on",
            "image": SimpleUploadedFile("w.PNG", PNG, content_type="image/png")})
        self.assertEqual(r.status_code, 302, r.context["form"].errors if r.context else "")
        card = HomeCard.objects.get(title="داگ واکر")
        path = os.path.join(settings.MEDIA_ROOT, card.image.name)
        self.assertTrue(os.path.exists(path))
        self.assertTrue(card.image.name.startswith("home/"))
        self.assertTrue(card.display_image.endswith(card.image.name))
        self.assertContains(self.client.get(reverse("core:home")), card.display_image)
        self.assertContains(self.client.get(reverse("core:settings")), "داگ واکر")
        self.client.post(reverse("core:card_delete", args=[card.pk]))
        self.assertFalse(os.path.exists(path))

    def test_card_validation(self):
        both = HomeCard(title="x", text="y", image_url="https://x.test/a.jpg", image=SimpleUploadedFile("a.png", PNG))
        with self.assertRaises(ValidationError):
            both.full_clean()
        bad = HomeCard(title="x", text="y", image=SimpleUploadedFile("a.exe", b"MZ"))
        with self.assertRaises(ValidationError) as cm:
            bad.full_clean()
        self.assertIn("image", cm.exception.message_dict)
        HomeCard(title="بدون عکس", text="y").full_clean()  # عکس اختیاری است

    def test_replacing_and_clearing_image_deletes_old_file(self):
        card = HomeCard(title="x", text="y", image=SimpleUploadedFile("a.png", PNG))
        card.save()
        first = os.path.join(settings.MEDIA_ROOT, card.image.name)
        self.assertTrue(os.path.exists(first))
        card.image = SimpleUploadedFile("b.png", PNG)
        card.save()
        self.assertFalse(os.path.exists(first))
        second = os.path.join(settings.MEDIA_ROOT, card.image.name)
        self.assertTrue(os.path.exists(second))
        card.image = None
        card.image_url = "https://x.test/c.jpg"
        card.save()
        self.assertFalse(os.path.exists(second))
        card.refresh_from_db()
        self.assertFalse(card.image)
        self.assertIsNone(card.storage_config)
        self.assertEqual(card.display_image, "https://x.test/c.jpg")

    def test_upload_failure_is_shown_not_500(self):
        from unittest import mock

        self.client.force_login(self.admin)
        with mock.patch("apps.core.models.HomeCard.save", side_effect=ConnectionError("down")):
            r = self.client.post(reverse("core:card_create"), {
                "title": "x", "text": "y", "sort_order": 0, "image": SimpleUploadedFile("a.png", PNG)})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "ناموفق")
        self.assertFalse(HomeCard.objects.exists())

    def test_uses_active_s3_config(self):
        from unittest import mock

        from apps.filestore.models import StorageConfig

        cfg = StorageConfig.objects.create(name="s3", bucket_name="b", access_key_id="a", secret_access_key="s",
                                           region_name="us-east-1", last_test_ok=True)
        cfg.is_active = True
        cfg.save()
        fake = mock.MagicMock()
        fake.save.side_effect = lambda name, content, max_length=None: name
        fake.url.side_effect = lambda name: f"https://cdn.test/{name}"
        with mock.patch("apps.filestore.storage.storage_for", return_value=fake):
            card = HomeCard(title="x", text="y", image=SimpleUploadedFile("a.png", PNG))
            card.save()
        self.assertEqual(card.storage_config_id, cfg.pk)
        with mock.patch("apps.filestore.mixins.storage_for", return_value=fake):
            self.assertTrue(card.display_image.startswith("https://cdn.test/home/"))
