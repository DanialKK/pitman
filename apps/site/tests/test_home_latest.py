from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.blog.models import Post
from apps.core.models import KennelSettings
from apps.pedigree.tests.factories import make_dog

NUMBERS = ["One", "Two", "Three", "Four", "Five", "Six", "Seven"]


class HomeLatestRowsTests(TestCase):
    def get_html(self):
        return self.client.get(reverse("site:home")).content.decode()

    def make_post(self, title, days_ago, **kwargs):
        kwargs.setdefault("status", "published")
        return Post.objects.create(
            title=title, content="<p>متن</p>",
            published_at=timezone.now() - timedelta(days=days_ago), **kwargs,
        )

    def test_empty_site_has_no_latest_sections(self):
        html = self.get_html()
        self.assertNotIn("data-home-latest", html)

    def test_latest_posts_are_five_newest_live_ones(self):
        # PostOne is the oldest ... PostSeven the newest
        for i, n in enumerate(NUMBERS):
            self.make_post(f"Post{n}", days_ago=len(NUMBERS) - i + 1)
        self.make_post("PostDraft", days_ago=1, status="draft")
        self.make_post("PostScheduled", days_ago=-3)  # published_at in the future
        html = self.get_html()
        self.assertIn('data-home-latest="posts"', html)
        for n in NUMBERS[2:]:
            self.assertIn(f"Post{n}", html)
        for n in NUMBERS[:2]:
            self.assertNotIn(f"Post{n}", html)
        self.assertNotIn("PostDraft", html)
        self.assertNotIn("PostScheduled", html)
        self.assertLess(html.index("PostSeven"), html.index("PostThree"))

    def test_latest_dogs_are_five_newest_public_ones(self):
        for n in NUMBERS:
            make_dog(f"Dog{n}", "M", is_public=True)
        make_dog("DogHidden", "F", is_public=False)
        html = self.get_html()
        self.assertIn('data-home-latest="dogs"', html)
        for n in NUMBERS[2:]:
            self.assertIn(f"Dog{n}", html)
        for n in NUMBERS[:2]:
            self.assertNotIn(f"Dog{n}", html)
        self.assertNotIn("DogHidden", html)
        self.assertLess(html.index("DogSeven"), html.index("DogThree"))

    def test_each_row_is_a_single_list_with_at_most_five_cards(self):
        for n in NUMBERS:
            make_dog(f"Dog{n}", "M", is_public=True)
            self.make_post(f"Post{n}", days_ago=len(NUMBERS))
        r = self.client.get(reverse("site:home"))
        self.assertEqual(len(r.context["latest_dogs"]), 5)
        self.assertEqual(len(r.context["latest_posts"]), 5)
        self.assertContains(r, 'class="home-row"', count=2)

    def test_blog_row_links_to_the_blog_list(self):
        self.make_post("PostOne", days_ago=1)
        self.assertContains(self.client.get(reverse("site:home")), reverse("site:blog_list"))


class HomeAboutCardTests(TestCase):
    def set_about(self, **fields):
        k = KennelSettings.load()
        for name, value in fields.items():
            setattr(k, name, value)
        k.save()

    def test_paragraphs_are_rendered_as_separate_blocks(self):
        self.set_about(full_description="بند اول\n\nبند دوم")
        html = self.client.get(reverse("site:home")).content.decode()
        self.assertIn("<p>بند اول</p>", html)
        self.assertIn("<p>بند دوم</p>", html)

    def about_section(self):
        html = self.client.get(reverse("site:home")).content.decode()
        start = html.index('id="about"')
        return html[start:html.index("</section>", start)]

    def test_no_contact_button_and_rules_button_only_with_rules(self):
        # the menu always links /rules/, so only the about section itself is checked
        rules_href = f'href="{reverse("site:rules")}"'
        self.set_about(full_description="متن", about_image_url="https://example.test/p.webp")
        for _ in range(2):  # with and without the tiled background
            section = self.about_section()
            self.assertNotIn(reverse("site:contact"), section)
            self.assertNotIn(rules_href, section)
            self.assertNotIn("data-about-actions", section)  # no button -> no border row either
            self.assertNotIn("border-t", section)
            self.set_about(about_image_url="")
        self.set_about(rules_html="<p>قانون</p>", about_image_url="https://example.test/p.webp")
        for _ in range(2):
            section = self.about_section()
            self.assertIn(rules_href, section)
            self.assertIn("data-about-actions", section)
            self.assertNotIn(reverse("site:contact"), section)
            self.set_about(about_image_url="")

    def test_rules_button_has_leading_document_icon(self):
        from apps.core.templatetags.core_tags import ICONS

        self.set_about(full_description="متن", rules_html="<p>قانون</p>")
        section = self.about_section()
        actions = section[section.index("data-about-actions"):]
        self.assertLess(actions.index("<svg"), actions.index("قوانین"))
        self.assertIn(ICONS["document-text"], actions)

    def test_card_is_glass_over_the_image_and_plain_without_it(self):
        self.set_about(full_description="متن", about_image_url="https://example.test/p.webp")
        section = self.about_section()
        self.assertIn("data-about-glass", section)
        self.assertIn("background:rgba(255,255,255,.72)", section)
        self.assertIn("-webkit-backdrop-filter:blur(14px)", section)
        self.assertIn("backdrop-filter:blur(14px)", section)
        self.assertIn("@supports not", section)  # solid white fallback without backdrop-filter support
        self.assertIn("box-shadow:0 12px 40px rgba(0,0,0,.35)", section)
        self.set_about(about_image_url="")
        section = self.about_section()
        self.assertNotIn("data-about-glass", section)
        self.assertIn("bg-white", section)

    def test_card_is_used_with_and_without_the_background_image(self):
        self.set_about(full_description="متن", about_image_url="https://example.test/p.webp")
        self.assertContains(self.client.get(reverse("site:home")), "about-text")
        self.set_about(about_image_url="")
        self.assertContains(self.client.get(reverse("site:home")), "about-text")


class DogListAndCardTests(TestCase):
    def test_dog_list_groups_public_dogs_by_breed_and_links_to_breed_pages(self):
        from apps.pedigree.models import Breed
        a = Breed.objects.create(name="نژادالف", slug="breed-a")
        b = Breed.objects.create(name="نژادبی", slug="breed-b")
        make_dog("ListDogA", "M", is_public=True, breed=a)
        make_dog("ListDogB", "F", is_public=True, breed=b)
        make_dog("ListNoBreed", "M", is_public=True)
        make_dog("ListHidden", "F", is_public=False, breed=a)
        r = self.client.get(reverse("site:dog_list"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual([g["title"] for g in r.context["groups"]], ["نژادالف", "نژادبی", "سایر سگ‌ها"])
        self.assertContains(r, reverse("site:breed_detail", args=["breed-a"]))
        self.assertContains(r, "مشاهدهٔ صفحهٔ نژاد")
        self.assertNotContains(r, "ListHidden")

    def test_breed_page_uses_the_same_listing_layout_with_variety_chips(self):
        from apps.pedigree.models import Breed, Variety
        breed = Breed.objects.create(name="نژادسی", slug="breed-c")
        variety = Variety.objects.create(breed=breed, name="زیررده‌سی", slug="variety-c")
        make_dog("BreedPageDog", "M", is_public=True, breed=breed, variety=variety)
        r = self.client.get(reverse("site:breed_detail", args=["breed-c"]))
        self.assertTemplateUsed(r, "site/dog_listing.html")
        self.assertEqual(r.context["chips_title"], "زیررده‌ها")
        self.assertContains(r, reverse("site:variety_detail", args=["breed-c", "variety-c"]))
        self.assertContains(r, "مشاهدهٔ صفحهٔ زیررده")
        self.assertContains(r, reverse("site:dog_list"))  # breadcrumb back to all dogs

    def test_hamburger_menu_links_to_all_dogs(self):
        self.assertContains(self.client.get(reverse("site:home")), "همهٔ سگ‌ها")

    def test_home_links_to_dog_list(self):
        make_dog("LinkDog", "M", is_public=True)
        self.assertContains(self.client.get(reverse("site:home")), reverse("site:dog_list"))

    def test_card_shows_breed_and_variety(self):
        from apps.pedigree.models import Breed, Variety
        breed = Breed.objects.create(name="نژادتست", slug="breed-test")
        variety = Variety.objects.create(breed=breed, name="زیرردهتست", slug="variety-test")
        make_dog("BVDog", "M", is_public=True, breed=breed, variety=variety)
        html = self.client.get(reverse("site:home")).content.decode()
        self.assertIn("نژادتست", html)
        self.assertIn("زیرردهتست", html)


class HomeLatestHeadingTests(TestCase):
    def test_bigger_heading_and_arrow_icons_with_inline_safe_geometry(self):
        make_dog("IconDog", "M", is_public=True)
        html = self.client.get(reverse("site:home")).content.decode()
        self.assertIn("home-latest-icon h-7 w-7", html)
        self.assertIn("home-latest-arrow h-6 w-6", html)
        self.assertIn(".home-latest-icon { width: 1.75rem; height: 1.75rem;", html)
        self.assertIn(".home-latest-arrow { width: 1.5rem; height: 1.5rem;", html)
        self.assertIn("flex-wrap: wrap", html)  # never overflows on a 360px screen
        self.assertNotIn("h-5 w-5\" aria-hidden=\"true\"><path d=\"M10.5 19.5", html)
