import importlib

from django.apps import apps as django_apps
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import Role
from apps.blog.models import Media
from apps.core.models import KennelSettings


def _media(name):
    return Media.objects.create(external_url=f"https://x.test/{name}.webp", kind="image")


class AboutLogoMediaTests(TestCase):
    def setUp(self):
        admin = get_user_model().objects.create_user("a", "a@x.test", "pw", role=Role.ADMIN)
        self.client.force_login(admin)

    def _post(self, **extra):
        data = {"name": "پیت من", "about_title": "معرفی ما", "default_generations": 4, "rules_title": "قوانین"}
        data.update(extra)
        return self.client.post(reverse("core:settings"), data)

    def test_about_image_is_required(self):
        r = self._post()
        self.assertEqual(r.status_code, 200)
        self.assertIn("about_image", r.context["form"].errors)
        self.assertContains(r, "عکس زمینهٔ «معرفی ما» الزامی است")

    def test_about_image_and_logo_saved_as_media(self):
        about, logo = _media("about"), _media("logo")
        r = self._post(about_image=about.pk, logo_image=logo.pk)
        self.assertEqual(r.status_code, 302)
        ks = KennelSettings.load()
        self.assertEqual((ks.about_image_id, ks.logo_image_id), (about.pk, logo.pk))
        self.assertEqual(ks.about_image_src, "https://x.test/about.webp")
        self.assertEqual(ks.logo_src, "https://x.test/logo.webp")

    def test_logo_is_optional(self):
        self.assertEqual(self._post(about_image=_media("a").pk).status_code, 302)
        self.assertIsNone(KennelSettings.load().logo_image_id)

    def test_panel_shows_pickers_with_help_text_and_required_mark(self):
        r = self.client.get(reverse("core:settings"))
        html = r.content.decode()
        self.assertEqual(html.count("data-media-field"), 5)          # دو عکس هدر + لوگو + عکس عنوان + معرفی ما
        self.assertIn("به‌صورت تکرارشونده", html)                   # راهنمای عکس معرفی ما
        self.assertIn("الزامی", html)
        self.assertNotIn('name="about_image_url"', html)              # دیگر فیلد لینک نیست
        self.assertNotIn('name="logo_url"', html)

    def test_required_picker_has_no_remove_button_but_logo_has(self):
        html = self.client.get(reverse("core:settings")).content.decode()
        # دو عکس هدر + لوگو + عکس عنوان دکمهٔ حذف دارند؛ عکس معرفی ما (الزامی) ندارد
        self.assertEqual(html.count("data-mf-remove"), 4)

    def test_media_used_as_about_or_logo_cannot_be_deleted(self):
        about, logo = _media("about"), _media("logo")
        self._post(about_image=about.pk, logo_image=logo.pk)
        for m in (about, logo):
            self.client.post(reverse("blog:media_delete", args=[m.pk]))
            self.assertTrue(Media.objects.filter(pk=m.pk).exists())

    def test_public_site_uses_media_for_about_background_and_logo(self):
        ks = KennelSettings.load()
        ks.full_description = "متن معرفی"
        ks.about_image, ks.logo_image = _media("about"), _media("logo")
        ks.save()
        html = self.client.get(reverse("site:home")).content.decode()
        self.assertIn("data-parallax-bg", html)
        self.assertIn("https://x.test/about.webp", html)
        self.assertIn('src="https://x.test/logo.webp"', html)

    def test_legacy_links_still_work_until_replaced(self):
        ks = KennelSettings.load()
        ks.full_description = "متن"
        ks.about_image_url, ks.logo_url = "https://x.test/old-about.jpg", "https://x.test/old-logo.png"
        ks.save()
        html = self.client.get(reverse("site:home")).content.decode()
        self.assertIn("https://x.test/old-about.jpg", html)
        self.assertIn("https://x.test/old-logo.png", html)


class ImportLegacyLinksMigrationTests(TestCase):
    def test_links_become_media_and_nothing_is_lost(self):
        ks = KennelSettings.load()
        ks.about_image_url, ks.logo_url = "https://x.test/a.jpg", "https://x.test/l.png"
        ks.save()
        mod = importlib.import_module("apps.core.migrations.0015_import_about_logo_links")
        mod.links_to_media(django_apps, None)
        ks.refresh_from_db()
        self.assertEqual(ks.about_image.external_url, "https://x.test/a.jpg")
        self.assertEqual(ks.logo_image.external_url, "https://x.test/l.png")
        self.assertEqual(Media.objects.count(), 2)
        mod.links_to_media(django_apps, None)                          # اجرای دوباره چیزی اضافه نمی‌کند
        self.assertEqual(Media.objects.count(), 2)
