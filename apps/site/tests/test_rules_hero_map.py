from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import Role
from apps.blog.models import Media
from apps.core.models import HomeCounter, KennelSettings
from django.contrib.auth import get_user_model


class RulesPageTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_rules_page_renders_sanitized_html_and_is_in_menu(self):
        ks = KennelSettings.load()
        ks.rules_title = "قوانین فروش"
        ks.rules_html = "<h2>بند یک</h2><p>متن</p><table><tr><td>x</td></tr></table>"
        ks.save()
        r = self.client.get(reverse("site:rules"))
        self.assertContains(r, "قوانین فروش")
        self.assertContains(r, "بند یک")
        self.assertContains(r, "blog-table-wrap")
        home = self.client.get(reverse("site:home"))
        self.assertContains(home, reverse("site:rules"))
        self.assertNotContains(home, "/about/")

    def test_empty_rules_shows_placeholder(self):
        self.assertContains(self.client.get(reverse("site:rules")), "به‌زودی")

    def test_about_page_is_gone(self):
        self.assertEqual(self.client.get("/about/").status_code, 404)


class ContactMapTests(TestCase):
    EMBED = "https://www.google.com/maps/embed?pb=!1m18!1m12!1m3!1d3239"

    def _set(self, **fields):
        ks = KennelSettings.load()
        for k, v in fields.items():
            setattr(ks, k, v)
        ks.save()
        return self.client.get(reverse("site:contact")).content.decode()

    def test_map_is_an_iframe_shown_before_the_text_address(self):
        html = self._set(map_url=self.EMBED, address="تهران، خیابان نمونه")
        self.assertIn(f'<iframe src="{self.EMBED}"', html)
        self.assertLess(html.index("<iframe"), html.index("تهران، خیابان نمونه"))

    def test_no_more_map_button(self):
        html = self._set(map_url=self.EMBED, address="x")
        self.assertNotIn("مشاهده روی نقشه", html)

    def test_no_map_only_address(self):
        html = self._set(map_url="", address="تهران، خیابان نمونه")
        self.assertNotIn("<iframe", html)
        self.assertIn("تهران، خیابان نمونه", html)

    def test_old_plain_map_link_is_not_embedded(self):
        html = self._set(map_url="https://maps.app.goo.gl/abc", address="x")
        self.assertNotIn("<iframe", html)
        self.assertNotIn("maps.app.goo.gl", html)


class HeroImageTests(TestCase):
    def _media(self, name):
        return Media.objects.create(external_url=f"https://x.test/{name}.png", kind="image")

    def _set(self, mobile=None, desktop=None):
        ks = KennelSettings.load()
        ks.hero_image_mobile, ks.hero_image_desktop = mobile, desktop
        ks.save()
        return self.client.get(reverse("site:home")).content.decode()

    def test_mobile_covers_header_and_desktop_is_left_cutout(self):
        html = self._set(self._media("m"), self._media("d"))
        self.assertIn("data-hero-mobile", html)
        self.assertIn("absolute inset-0 -z-10 overflow-hidden md:hidden", html)  # کل هدر موبایل را می‌پوشاند
        self.assertNotIn("blur", html)
        self.assertIn("md:hidden", html)
        self.assertIn("data-hero-desktop", html)
        self.assertIn("https://x.test/d.png", html)
        self.assertIn("data-hero-art", html)
        self.assertNotIn("<picture", html)

    def test_desktop_only_image_also_fills_mobile_hero_so_it_is_never_black(self):
        html = self._set(None, self._media("d"))
        self.assertIn("data-hero-mobile", html)

    def test_desktop_image_without_counters_stays_inside_hero(self):
        html = self._set(None, self._media("d"))
        self.assertIn("data-hero-desktop", html)
        self.assertIn('data-hero-grid="plain"', html)

    def test_desktop_image_extends_behind_counters_which_paint_above(self):
        HomeCounter.objects.create(title="سگ‌ها", number=12)
        html = self._set(None, self._media("d"))
        self.assertIn('data-hero-grid="counters"', html)
        self.assertRegex(html, r'<section class="relative z-10[^"]*-mt-12')
        self.assertNotIn("gradient", html.split("<main")[1].split("</main>")[0])
        self.assertNotIn("mask", html.split("<main")[1].split("</main>")[0])

    def test_only_mobile_image_covers_desktop_too(self):
        html = self._set(self._media("m"), None)
        self.assertNotIn("data-hero-desktop", html)
        self.assertIn("md:block", html)

    def test_no_hero_images(self):
        html = self._set()
        self.assertNotIn("data-hero-mobile", html)
        self.assertNotIn("data-hero-desktop", html)


class PanelSettingsTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_user("a", "a@x.test", "pw", role=Role.ADMIN)
        self.client.force_login(self.admin)
        self.about = Media.objects.create(external_url="https://x.test/about.webp", kind="image")

    def _post(self, **extra):
        data = {"name": "پیت من", "about_title": "معرفی ما", "default_generations": 4, "rules_title": "قوانین",
                "about_image": self.about.pk}
        data.update(extra)
        return self.client.post(reverse("core:settings"), data)

    def test_rules_html_is_sanitized_on_save(self):
        r = self._post(rules_html='<h1>عنوان</h1><script>alert(1)</script><p onclick="x()">متن</p>')
        self.assertEqual(r.status_code, 302)
        html = KennelSettings.load().rules_html
        self.assertNotIn("script", html)
        self.assertNotIn("onclick", html)
        self.assertIn("<h2>عنوان</h2>", html)

    def test_hero_images_saved_and_media_in_use_cannot_be_deleted(self):
        m = Media.objects.create(external_url="https://x.test/m.jpg", kind="image")
        self.assertEqual(self._post(hero_image_mobile=m.pk).status_code, 302)
        self.assertEqual(KennelSettings.load().hero_image_mobile_id, m.pk)
        self.client.post(reverse("blog:media_delete", args=[m.pk]))
        self.assertTrue(Media.objects.filter(pk=m.pk).exists())

    def test_media_used_in_rules_cannot_be_deleted(self):
        m = Media.objects.create(external_url="https://x.test/r.jpg", kind="image")
        ks = KennelSettings.load()
        ks.rules_html = f'<p><img src="https://x.test/r.jpg" data-media-id="{m.pk}"></p>'
        ks.save()
        self.client.post(reverse("blog:media_delete", args=[m.pk]))
        self.assertTrue(Media.objects.filter(pk=m.pk).exists())

    def test_settings_page_has_editor_and_hero_pickers(self):
        r = self.client.get(reverse("core:settings"))
        self.assertContains(r, 'data-target="id_rules_html"')
        self.assertContains(r, "data-media-field")
        self.assertNotContains(r, "· شجره‌نامه")


class SidebarTests(TestCase):
    def test_panel_brand_has_no_pedigree_word(self):
        u = get_user_model().objects.create_user("v", "v@x.test", "pw", role=Role.VIEWER)
        self.client.force_login(u)
        r = self.client.get(reverse("core:dashboard"))
        self.assertNotContains(r, "· شجره‌نامه")
