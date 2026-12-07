from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from apps.core.models import HomeCard, HomeCounter, Sponsor

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


def make_sponsor(text="", **kw):
    return Sponsor.objects.create(
        image=SimpleUploadedFile("s.png", PNG, content_type="image/png"), hover_text=text, **kw)


class HomeSponsorsTests(TestCase):
    def get_html(self):
        return self.client.get(reverse("site:home")).content.decode()

    def test_hidden_when_no_sponsors(self):
        html = self.get_html()
        self.assertNotIn("data-sponsors", html)
        self.assertNotIn("sp-track", html)

    def test_inactive_sponsor_is_excluded(self):
        make_sponsor("Visible")
        make_sponsor("Hidden", is_active=False)
        html = self.get_html()
        self.assertIn('data-tip="Visible"', html)
        self.assertNotIn("Hidden", html)

    def test_ordered_by_sort_order_then_id(self):
        make_sponsor("Bravo", sort_order=2)
        make_sponsor("Alpha", sort_order=1)
        make_sponsor("Charlie", sort_order=2)
        r = self.client.get(reverse("site:home"))
        self.assertEqual([s.hover_text for s in r.context["sponsors"]], ["Alpha", "Bravo", "Charlie"])

    def test_page_order_hero_counters_sponsors_services(self):
        HomeCounter.objects.create(title="c", number=5)
        HomeCard.objects.create(title="خدمت", text="متن")
        make_sponsor("Order")
        html = self.get_html()
        positions = [html.index(m) for m in ("data-hero", 'aria-label="آمار"', "data-sponsors", "data-ring-stage")]
        self.assertEqual(positions, sorted(positions))

    def test_loop_structure_rtl_track_with_aria_hidden_clone(self):
        for n in range(5):
            make_sponsor(f"S{n}")
        r = self.client.get(reverse("site:home"))
        html = r.content.decode()
        self.assertEqual(len(r.context["sponsor_repeats"]), 3)  # ceil(12 / 5)
        self.assertEqual(r.context["sponsor_seconds"], 45)      # 5 * 3 * 3
        self.assertIn('dir="ltr" class="sp-track"', html)
        self.assertEqual(html.count('class="sp-half"'), 2)
        self.assertEqual(html.count('class="sp-half" aria-hidden="true"'), 1)
        self.assertEqual(html.count('<div class="sp-item"'), 2 * 5 * 3)
        self.assertIn("translateX(-50%)", html)
        self.assertIn("prefers-reduced-motion", html)
        self.assertIn('loading="lazy"', html)

    def test_twelve_logos_need_no_repeat(self):
        for n in range(12):
            make_sponsor(f"S{n}")
        r = self.client.get(reverse("site:home"))
        self.assertEqual(len(r.context["sponsor_repeats"]), 1)
        self.assertEqual(r.context["sponsor_seconds"], 36)

    def test_no_forbidden_strings(self):
        make_sponsor("Tip")
        html = self.get_html()
        self.assertNotIn("10000px", html)
        self.assertNotIn("left:-", html.replace(" ", ""))
