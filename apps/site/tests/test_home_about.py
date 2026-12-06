from django.test import TestCase
from django.urls import reverse

from apps.core.models import KennelSettings


class HomeAboutTests(TestCase):
    def get_home(self):
        return self.client.get(reverse("site:home"))

    def set_about(self, **fields):
        k = KennelSettings.load()
        for name, value in fields.items():
            setattr(k, name, value)
        k.save()

    def test_without_image_keeps_the_plain_white_section(self):
        self.set_about(full_description="متن معرفی")
        r = self.get_home()
        self.assertContains(r, "متن معرفی")
        self.assertContains(r, 'id="about"')
        self.assertNotContains(r, "data-parallax-bg")
        self.assertNotContains(r, "about-parallax.js")

    def test_image_becomes_a_repeating_parallax_background(self):
        self.set_about(full_description="متن معرفی", about_image_url="https://example.test/pattern.webp")
        r = self.get_home()
        html = r.content.decode()
        self.assertContains(r, "data-parallax-bg")
        self.assertContains(r, "about-parallax.js")
        self.assertIn("background-repeat:repeat", html)
        self.assertIn("https://example.test/pattern.webp", html)
        self.assertNotIn("<img src=\"https://example.test/pattern.webp\"", html)   # no longer a normal <img>
        self.assertIn("متن معرفی", html)

    def test_image_url_cannot_break_out_of_the_css_string(self):
        self.set_about(full_description="x", about_image_url="https://example.test/a');color:red;('.png")
        html = self.get_home().content.decode()
        self.assertNotIn("a');color:red", html)

    def test_no_description_means_no_about_section(self):
        self.set_about(full_description="", about_image_url="https://example.test/p.webp")
        r = self.get_home()
        self.assertNotContains(r, "data-parallax-bg")
        self.assertNotContains(r, 'id="about"')

    def test_script_file_is_collected_as_static(self):
        from django.contrib.staticfiles import finders
        self.assertIsNotNone(finders.find("site/about-parallax.js"))
