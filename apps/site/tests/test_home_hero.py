from django.test import TestCase
from django.urls import reverse

from apps.blog.models import Media
from apps.core.models import KennelSettings
from apps.pedigree.tests.factories import make_dog


class HomeHeroTests(TestCase):
    def get_html(self):
        return self.client.get(reverse("site:home")).content.decode()

    def test_name_en_text_without_title_graphic(self):
        KennelSettings.objects.update_or_create(pk=1, defaults={"name": "پیت من", "name_en": "Pit Man"})
        html = self.get_html()
        self.assertIn("PIT MAN", html)
        self.assertNotIn("data-title-graphic", html)

    def test_title_graphic_replaces_name_en_text(self):
        ks = KennelSettings.load()
        ks.name, ks.name_en = "پیت من", "Pit Man"
        ks.title_graphic = Media.objects.create(external_url="https://x.test/t.png", kind="image")
        ks.save()
        html = self.get_html()
        self.assertIn("data-title-graphic", html)
        self.assertIn('src="https://x.test/t.png"', html)
        self.assertIn('alt="Pit Man"', html)
        self.assertNotIn("PIT MAN", html)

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
