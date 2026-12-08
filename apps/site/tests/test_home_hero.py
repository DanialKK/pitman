from django.test import TestCase
from django.urls import reverse

from apps.blog.models import Media
from apps.core.models import KennelSettings
from apps.pedigree.tests.factories import make_dog


class HomeHeroTests(TestCase):
    def get_html(self):
        return self.client.get(reverse("site:home")).content.decode()

    def test_no_fallback_text_without_title_graphic(self):
        KennelSettings.objects.update_or_create(pk=1, defaults={"name": "پیت من", "name_en": "Pit Man"})
        html = self.get_html()
        self.assertNotIn("PIT MAN", html)
        self.assertNotIn("data-title-graphic", html)

    def test_title_graphic_then_short_description(self):
        ks = KennelSettings.load()
        ks.name, ks.name_en, ks.short_description = "پیت من", "Pit Man", "توضیح کوتاه"
        ks.title_graphic = Media.objects.create(external_url="https://x.test/t.png", kind="image")
        ks.save()
        html = self.get_html()
        self.assertIn('src="https://x.test/t.png"', html)
        self.assertIn('alt="Pit Man"', html)
        self.assertNotIn("PIT MAN", html)
        self.assertLess(html.index("data-title-graphic"), html.index("data-short-description"))

    def test_graphic_alt_falls_back_to_name(self):
        ks = KennelSettings.load()
        ks.name, ks.name_en = "پیت من", ""
        ks.title_graphic = Media.objects.create(external_url="https://x.test/t.png", kind="image")
        ks.save()
        self.assertIn('alt="پیت من"', self.get_html())

    def test_hero_has_no_buttons_and_no_title_h1(self):
        ks = KennelSettings.load()
        ks.name, ks.phone, ks.short_description = "پیت من", "0912", "توضیح"
        ks.save()
        html = self.get_html()
        hero = html[html.index("data-hero"):html.index('aria-label="آمار"') if 'aria-label="آمار"' in html else None]
        self.assertNotIn("<a ", hero.split("data-hero-art")[0])
        self.assertNotIn("<h1", hero)
        self.assertIn("data-short-description", hero)

    def test_hero_with_nothing_set_still_renders(self):
        KennelSettings.objects.update_or_create(pk=1, defaults={"name": "پیت من", "name_en": "", "short_description": ""})
        r = self.client.get(reverse("site:home"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "data-hero-text")

    def test_exactly_one_h1_and_it_is_the_header_name(self):
        KennelSettings.objects.update_or_create(pk=1, defaults={"name": "پیت من"})
        html = self.get_html()
        self.assertEqual(html.count("<h1"), 1)
        self.assertRegex(html, r'<h1[^>]*data-site-name[^>]*>پیت من</h1>')

    def test_header_name_is_not_h1_on_other_pages_and_keeps_classes(self):
        import re

        classes = {}
        for name in ("site:home", "site:contact", "site:rules"):
            html = self.client.get(reverse(name)).content.decode()
            tag = re.search(r'<(h1|div)[^>]*data-site-name', html).group(1)
            classes[name] = (tag, re.search(r'<(?:h1|div) class="([^"]*)" data-site-name', html).group(1))
        self.assertEqual(classes["site:home"][0], "h1")
        self.assertEqual(classes["site:contact"][0], "div")
        self.assertEqual({c for _, c in classes.values()}, {"min-w-0 truncate text-lg font-bold"})
        self.assertEqual(self.client.get(reverse("site:contact")).content.decode().count("<h1"), 1)  # its own h1

    def test_new_row_titles_and_no_old_arrow(self):
        make_dog("DogOne", "M", is_public=True)
        html = self.get_html()
        self.assertIn('aria-label="جدیدترین سگ‌ها"', html)
        self.assertNotIn("آخرین سگ", html)
        self.assertNotIn("←", html)

    def test_counter_script_uses_fa_ir(self):
        html = self.get_html()
        self.assertIn('toLocaleString("fa-IR")', html)
        self.assertNotIn('toLocaleString("en-US")', html)
