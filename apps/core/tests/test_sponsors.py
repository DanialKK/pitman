import os

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.core.models import Sponsor

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


def logo(name="a.png"):
    return SimpleUploadedFile(name, PNG, content_type="image/png")


class SponsorPanelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.editor = User.objects.create_user("e", password="pw", role="editor")
        cls.admin = User.objects.create_user("a", password="pw", role="admin")

    def test_only_admin_can_manage(self):
        s = Sponsor.objects.create(image=logo())
        urls = [reverse("core:sponsor_create"), reverse("core:sponsor_update", args=[s.pk]),
                reverse("core:sponsor_delete", args=[s.pk])]
        self.client.logout()
        self.assertEqual(self.client.get(urls[0]).status_code, 302)  # ناشناس → ورود
        self.client.force_login(self.editor)
        for u in urls:
            self.assertEqual(self.client.get(u).status_code, 403, u)
            self.assertEqual(self.client.post(u, {}).status_code, 403, u)
        self.client.force_login(self.admin)
        for u in urls:
            self.assertEqual(self.client.get(u).status_code, 200, u)

    def test_create_update_delete_and_file_cleanup(self):
        self.client.force_login(self.admin)
        r = self.client.post(reverse("core:sponsor_create"), {
            "image": logo("w.PNG"), "hover_text": "اسپانسر ۱", "sort_order": 1, "is_active": "on"})
        self.assertRedirects(r, reverse("core:settings"), fetch_redirect_response=False)
        sp = Sponsor.objects.get()
        path = os.path.join(settings.MEDIA_ROOT, sp.image.name)
        self.assertTrue(sp.image.name.startswith("sponsors/"))
        self.assertTrue(os.path.exists(path))
        self.assertTrue(sp.display_image.endswith(sp.image.name))
        page = self.client.get(reverse("core:settings"))
        self.assertContains(page, "افزودن لوگو")
        self.assertContains(page, sp.display_image)
        self.assertContains(page, reverse("core:sponsor_update", args=[sp.pk]))

        r = self.client.post(reverse("core:sponsor_update", args=[sp.pk]), {"hover_text": "نام تازه", "sort_order": 2})
        self.assertEqual(r.status_code, 302, r.context["form"].errors if r.context else "")
        sp.refresh_from_db()
        self.assertEqual((sp.hover_text, sp.sort_order, sp.is_active), ("نام تازه", 2, False))
        self.assertTrue(os.path.exists(path))  # بدون آپلود جدید، فایل می‌ماند

        self.client.post(reverse("core:sponsor_delete", args=[sp.pk]))
        self.assertFalse(Sponsor.objects.exists())
        self.assertFalse(os.path.exists(path))

    def test_image_is_required_and_has_no_link_field(self):
        self.client.force_login(self.admin)
        r = self.client.post(reverse("core:sponsor_create"), {"hover_text": "x"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("image", r.context["form"].errors)
        self.assertEqual(set(r.context["form"].fields), {"image", "hover_text", "sort_order", "is_active"})
        self.assertFalse(Sponsor.objects.exists())

    def test_validation(self):
        with self.assertRaises(ValidationError) as cm:
            Sponsor(image=SimpleUploadedFile("a.exe", b"MZ")).full_clean()
        self.assertIn("image", cm.exception.message_dict)
        Sponsor(image=logo()).full_clean()  # متن هاور اختیاری است
        self.assertEqual(Sponsor._meta.get_field("hover_text").max_length, 120)

    def test_replacing_image_deletes_old_file(self):
        sp = Sponsor.objects.create(image=logo())
        first = os.path.join(settings.MEDIA_ROOT, sp.image.name)
        sp.image = logo("b.png")
        sp.save()
        self.assertFalse(os.path.exists(first))
        os.remove(os.path.join(settings.MEDIA_ROOT, sp.image.name))
