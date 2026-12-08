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

    def test_card_text_is_big_and_button_only_with_label_and_url(self):
        HomeCard.objects.create(title="با دکمه", text="x", button_label="بیشتر", button_url="/contact/")
        HomeCard.objects.create(title="بی‌دکمه", text="y")
        html = self.get_home().content.decode()
        self.assertEqual(html.count("data-card-button"), 1)
        start = html.index("data-card-button")
        tag = html[html.rindex("<a ", 0, start):html.index("</a>", start)]
        self.assertIn('href="/contact/"', tag)
        self.assertIn("بیشتر", tag)
        card = html[html.index("data-ring-item"):html.index("</article>", html.index("data-ring-item"))]
        for big in ("text-2xl", "sm:text-3xl", "text-base", "leading-8", "sm:text-lg", "line-clamp-6"):
            self.assertIn(big, card)
        self.assertNotIn("<button", html[html.index("data-ring>"):html.index("ring-carousel.js")])

    def test_carousel_script_lets_links_through_and_unfocuses_clones(self):
        path = finders.find("site/ring-carousel.js")
        with open(path, encoding="utf-8") as f:
            js = f.read()
        self.assertIn('closest("a")', js)
        self.assertIn('setAttribute("tabindex", "-1")', js)

    def test_ring_has_no_title_buttons_dots_or_hint_text(self):
        HomeCard.objects.create(title="اول", text="x")
        HomeCard.objects.create(title="دوم", text="y")
        html = self.get_home().content.decode()
        for gone in ("data-ring-head", "data-ring-foot", "data-ring-controls",
                     "data-ring-prev", "data-ring-next", "data-ring-dot"):
            self.assertNotIn(gone, html)
        self.assertNotIn("اسکرول کنید یا کارت‌ها را بکشید", html)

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
        start = html.index("data-ring>")
        section_tag = html[html.rindex("<section", 0, start):start]
        # `overflow-hidden` on the section would stop `position: sticky` from working
        self.assertIn("overflow-x-clip", section_tag)
        self.assertNotIn("overflow-hidden", section_tag)
        self.assertIn("sticky", html[start:html.index("data-ring-stage", start)])

    def test_section_has_tight_vertical_spacing(self):
        HomeCard.objects.create(title="a", text="b")
        HomeCard.objects.create(title="c", text="d")
        html = self.get_home().content.decode()
        start = html.index("data-ring>")
        section_tag = html[html.rindex("<section", 0, start):start]
        # the pinned area already fills the screen, so the section itself adds only a little space
        self.assertIn("py-4", section_tag)
        self.assertNotIn("py-14", section_tag)
        self.assertNotIn("sm:py-20", section_tag)



class RingButtonClickTests(TestCase):
    """The click fix itself (pointer-events on the front card only) is browser behaviour; here: markup and script contract."""

    def test_button_markup_has_href_and_only_valid_urls(self):
        HomeCard.objects.create(title="با دکمه", text="متن", button_label="برو", button_url="/rules/")
        HomeCard.objects.create(title="بدون دکمه", text="متن")
        html = self.client.get(reverse("site:home")).content.decode()
        self.assertEqual(html.count("data-card-button"), 1)
        self.assertRegex(html, r'<a href="/rules/" data-card-button')

    def test_script_gives_pointer_events_to_front_card_only(self):
        from pathlib import Path

        src = (Path(__file__).resolve().parents[1] / "static" / "site" / "ring-carousel.js").read_text()
        self.assertIn('style.pointerEvents = i === front ? "auto" : "none"', src)
        render = src[src.index("function render()"):src.index("// ---------- اسکرول")]
        self.assertIn("pointerEvents", render)  # refreshed on every rotation (drag, scroll, keys)
        self.assertIn('closest("a")', src)       # a press on a link is never swallowed by the drag handler

    def test_no_js_fallback_markup_untouched(self):
        HomeCard.objects.create(title="a", text="b", button_label="x", button_url="/")
        html = self.client.get(reverse("site:home")).content.decode()
        self.assertNotIn("pointer-events:none", html.replace(" ", ""))
        self.assertIn("sm:grid-cols-2", html)

    def test_cards_section_comes_after_sponsors_strip(self):
        from apps.core.models import Sponsor
        from django.core.files.uploadedfile import SimpleUploadedFile

        Sponsor.objects.create(image=SimpleUploadedFile("s.png", b"\x89PNG\r\n\x1a\n" + b"0" * 64, content_type="image/png"))
        HomeCard.objects.create(title="a", text="b")
        html = self.client.get(reverse("site:home")).content.decode()
        self.assertLess(html.index("data-sponsors"), html.index("data-ring>"))
