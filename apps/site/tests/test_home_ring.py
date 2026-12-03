from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse

from apps.core.models import HomeCard


class HomeRingTests(TestCase):
    def get_home(self):
        return self.client.get(reverse("site:home"))

    def test_no_cards_means_no_ring(self):
        r = self.get_home()
        self.assertNotContains(r, "data-ring-stage")
        self.assertNotContains(r, "ring-carousel.js")

    def test_cards_render_inside_the_ring_with_text_on_the_image(self):
        HomeCard.objects.create(title="خدمت یک", text="متن یک", image_url="https://example.test/a.jpg")
        HomeCard.objects.create(title="خدمت دو", text="متن دو")
        r = self.get_home()
        self.assertContains(r, "data-ring-stage")
        self.assertContains(r, "data-ring-track")
        self.assertContains(r, 'draggable="false"')           # the image can't be dragged away
        self.assertContains(r, "خدمت یک")
        self.assertContains(r, "خدمت دو")
        self.assertContains(r, "ring-carousel.js")
        html = r.content.decode()
        start = html.index("data-ring-item")
        card = html[start:html.index("</article>", start)]
        # image fills the card, text sits on it, no border or ring around the card
        self.assertIn("absolute inset-0", card)
        self.assertIn("from-black", card)                       # darkening overlay
        self.assertIn("خدمت یک", card)
        for frame in ("border", "ring-1", "shadow", "bg-white"):
            self.assertNotIn(frame, card)

    def test_controls_only_when_there_is_more_than_one_card(self):
        HomeCard.objects.create(title="تنها", text="x")
        self.assertNotContains(self.get_home(), "data-ring-controls")
        HomeCard.objects.create(title="دوم", text="y")
        r = self.get_home()
        self.assertContains(r, "data-ring-controls")
        self.assertContains(r, "data-ring-prev")
        self.assertContains(r, "data-ring-next")
        self.assertEqual(r.content.decode().count("data-ring-dot"), 2)

    def test_inactive_cards_are_not_shown(self):
        HomeCard.objects.create(title="فعال", text="x")
        HomeCard.objects.create(title="غیرفعال", text="y", is_active=False)
        r = self.get_home()
        self.assertContains(r, "فعال")
        self.assertNotContains(r, "غیرفعال")

    def test_script_is_self_hosted(self):
        self.assertIsNotNone(finders.find("site/ring-carousel.js"))
        HomeCard.objects.create(title="a", text="b")
        r = self.get_home()
        self.assertNotContains(r, "cdn.jsdelivr.net")
        self.assertNotContains(r, "unpkg.com")

    def test_section_is_pinned_while_scrolling_and_nothing_blocks_sticky(self):
        HomeCard.objects.create(title="a", text="b")
        HomeCard.objects.create(title="c", text="d")
        html = self.get_home().content.decode()
        self.assertIn("data-ring-pin", html)
        self.assertIn("data-ring-sticky", html)
        self.assertIn("data-ring-head", html)
        self.assertIn("data-ring-foot", html)
        start = html.index("data-ring>")
        section_tag = html[html.rindex("<section", 0, start):start]
        # `overflow-hidden` on the section would stop `position: sticky` from working
        self.assertIn("overflow-x-clip", section_tag)
        self.assertNotIn("overflow-hidden", section_tag)
        self.assertIn("sticky", html[start:html.index("data-ring-stage", start)])
