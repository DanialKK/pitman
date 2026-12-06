from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from apps.accounts.models import Role
from apps.blog.models import Media
from apps.core.maps import extract_map_embed_url
from apps.core.models import KennelSettings

EMBED = "https://www.google.com/maps/embed?pb=!1m18!1m12!1m3!1d3239!2d51.3!3d35.7"
IFRAME = (f'<iframe src="{EMBED.replace("&", "&amp;")}" width="600" height="450" style="border:0;" '
          'allowfullscreen="" loading="lazy" referrerpolicy="no-referrer-when-downgrade"></iframe>')


class ExtractMapEmbedTests(SimpleTestCase):
    def test_plain_embed_url_and_full_iframe_code(self):
        self.assertEqual(extract_map_embed_url(EMBED), EMBED)
        self.assertEqual(extract_map_embed_url(IFRAME), EMBED)
        self.assertEqual(extract_map_embed_url(f"  {EMBED}\n"), EMBED)

    def test_html_escaped_ampersand_is_unescaped(self):
        raw = '<iframe src="https://www.google.com/maps/embed?pb=a&amp;hl=fa"></iframe>'
        self.assertEqual(extract_map_embed_url(raw), "https://www.google.com/maps/embed?pb=a&hl=fa")

    def test_legacy_output_embed_form(self):
        u = "https://maps.google.com/maps?q=tehran&output=embed"
        self.assertEqual(extract_map_embed_url(u), u)

    def test_rejects_everything_that_cannot_or_should_not_be_framed(self):
        for bad in (
            "", "   ",
            "https://maps.app.goo.gl/abc",
            "https://www.google.com/maps/place/Tehran",
            "https://www.google.com/maps?q=tehran",
            "http://www.google.com/maps/embed?pb=x",              # بدون https
            "https://evil.test/maps/embed?pb=x",
            "https://www.google.com.evil.test/maps/embed?pb=x",
            "https://user@www.google.com/maps/embed?pb=x",
            "https://www.google.com:8443/maps/embed?pb=x",
            "javascript:alert(1)",
            "<iframe></iframe>",
            '<iframe src="https://evil.test/x"></iframe>',
            "https://www.google.com/maps/embed?pb=x y",
        ):
            self.assertEqual(extract_map_embed_url(bad), "", bad)


class MapSettingsFormTests(TestCase):
    def setUp(self):
        admin = get_user_model().objects.create_user("a", "a@x.test", "pw", role=Role.ADMIN)
        self.client.force_login(admin)
        self.about = Media.objects.create(external_url="https://x.test/a.webp", kind="image")

    def _post(self, **extra):
        data = {"name": "پیت من", "about_title": "معرفی ما", "default_generations": 4, "rules_title": "قوانین",
                "about_image": self.about.pk}
        data.update(extra)
        return self.client.post(reverse("core:settings"), data)

    def test_full_iframe_code_is_saved_as_clean_src(self):
        self.assertEqual(self._post(map_url=IFRAME).status_code, 302)
        self.assertEqual(KennelSettings.load().map_url, EMBED)

    def test_plain_link_is_rejected_with_help(self):
        r = self._post(map_url="https://maps.app.goo.gl/abc")
        self.assertEqual(r.status_code, 200)
        self.assertIn("map_url", r.context["form"].errors)
        self.assertContains(r, "Embed a map")

    def test_map_is_optional(self):
        self.assertEqual(self._post(map_url="").status_code, 302)
        self.assertEqual(KennelSettings.load().map_url, "")

    def test_panel_help_explains_how_to_get_the_embed_code(self):
        r = self.client.get(reverse("core:settings"))
        self.assertContains(r, "Embed a map")
        self.assertContains(r, "آدرس فریم نقشهٔ گوگل")
