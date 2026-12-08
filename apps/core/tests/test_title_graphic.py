from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import Role
from apps.blog.models import Media
from apps.core.models import KennelSettings


def _media(name):
    return Media.objects.create(external_url=f"https://x.test/{name}.png", kind="image")


class TitleGraphicTests(TestCase):
    def setUp(self):
        admin = get_user_model().objects.create_user("a", "a@x.test", "pw", role=Role.ADMIN)
        self.client.force_login(admin)

    def _post(self, **extra):
        data = {"name": "پیت من", "about_title": "معرفی ما", "default_generations": 4, "rules_title": "قوانین",
                "about_image": _media("about").pk}
        data.update(extra)
        return self.client.post(reverse("core:settings"), data)

    def test_empty_by_default(self):
        ks = KennelSettings.load()
        self.assertIsNone(ks.title_graphic_id)
        self.assertEqual(ks.title_graphic_src, "")

    def test_saved_through_the_settings_form(self):
        graphic = _media("title")
        self.assertEqual(self._post(title_graphic=graphic.pk).status_code, 302)
        ks = KennelSettings.load()
        self.assertEqual(ks.title_graphic_id, graphic.pk)
        self.assertEqual(ks.title_graphic_src, "https://x.test/title.png")
        self.assertEqual(self._post().status_code, 302)  # خالی = برداشتن عکس
        self.assertEqual(KennelSettings.load().title_graphic_src, "")

    def test_picker_and_help_text_in_panel(self):
        html = self.client.get(reverse("core:settings")).content.decode()
        self.assertIn('name="title_graphic"', html)
        self.assertIn("خالی = چیزی نمایش داده نمی‌شود", html)

    def test_media_used_as_title_graphic_cannot_be_deleted_and_set_null_on_delete(self):
        graphic = _media("title")
        self._post(title_graphic=graphic.pk)
        self.assertTrue(graphic.used_in_settings())
        self.client.post(reverse("blog:media_delete", args=[graphic.pk]))
        self.assertTrue(Media.objects.filter(pk=graphic.pk).exists())
        Media.objects.filter(pk=graphic.pk).delete()  # SET_NULL
        self.assertIsNone(KennelSettings.load().title_graphic_id)
