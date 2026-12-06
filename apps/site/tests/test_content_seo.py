import re

from django.test import TestCase
from django.urls import reverse

from apps.blog.models import Media, Post
from apps.blog.render import render_html
from apps.core.models import HomeCard, KennelSettings
from apps.pedigree.models import Breed, DogMedia, Variety
from apps.pedigree.tests.factories import make_dog


def imgs(html):
    return re.findall(r"<img\b[^>]*>", html)


class HomeImageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ks = KennelSettings.load()
        ks.hero_image_mobile = Media.objects.create(external_url="https://x.test/m.jpg")
        ks.hero_image_desktop = Media.objects.create(external_url="https://x.test/d.png")
        ks.save()
        HomeCard.objects.create(title="مشاوره", text="متن", image_url="https://x.test/c.jpg", is_active=True)

    def test_hero_images_not_lazy_and_first_has_priority(self):
        html = self.client.get(reverse("site:home")).content.decode()
        heroes = [t for t in imgs(html) if "x.test/m.jpg" in t or "x.test/d.png" in t]
        self.assertTrue(heroes)
        for tag in heroes:
            self.assertNotIn('loading="lazy"', tag)
        first = next(t for t in imgs(html) if "x.test/m.jpg" in t)
        self.assertIn('fetchpriority="high"', first)

    def test_cards_have_sr_only_h2_and_empty_alt_images(self):
        html = self.client.get(reverse("site:home")).content.decode()
        self.assertIn('<h2 class="sr-only">خدمات ما</h2>', html)
        self.assertLess(html.index("خدمات ما</h2>"), html.index("<h3 "))
        card = next(t for t in imgs(html) if "x.test/c.jpg" in t)
        self.assertIn('alt=""', card)
        self.assertIn('loading="lazy"', card)


class AltTextTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.breed = Breed.objects.create(name="دوبرمن")
        cls.variety = Variety.objects.create(breed=cls.breed, name="اروپایی")
        cls.dog = make_dog("Rex", "M", is_public=True, breed=cls.breed, variety=cls.variety)
        DogMedia.objects.create(dog=cls.dog, url="https://x.test/rex.jpg", is_cover=True)
        cls.plain = make_dog("Bare", "F", is_public=True, breed=cls.breed)
        DogMedia.objects.create(dog=cls.plain, url="https://x.test/bare.jpg", is_cover=True, caption="توضیح عکس")

    def card_tag(self, dog_url_part):
        r = self.client.get(reverse("site:variety_detail", args=[self.breed.slug, self.variety.slug]))
        return next(t for t in imgs(r.content.decode()) if dog_url_part in t)

    def test_dog_card_alt_uses_name_and_variety(self):
        tag = self.card_tag("rex.jpg")
        self.assertIn('alt="Rex - اروپایی"', tag)
        self.assertIn('decoding="async"', tag)

    def test_dog_page_alt_and_breed_fallback_and_caption(self):
        page = self.client.get(reverse("site:dog_detail", args=[self.dog.slug])).content.decode()
        self.assertIn('alt="Rex - اروپایی"', next(t for t in imgs(page) if "rex.jpg" in t))
        self.assertEqual(self.plain.image_alt, "Bare - دوبرمن")
        page = self.client.get(reverse("site:dog_detail", args=[self.plain.slug])).content.decode()
        self.assertIn('alt="توضیح عکس"', next(t for t in imgs(page) if "bare.jpg" in t))


class PostContentTests(TestCase):
    def test_post_css_in_head(self):
        post = Post.objects.create(title="عنوان", slug="p1", content="<p>x</p>", status="published")
        html = self.client.get(reverse("site:post_detail", args=[post.slug])).content.decode()
        link = html.index("blog/blog-content.css")
        self.assertLess(link, html.index("</head>"))

    def test_render_adds_lazy_and_alt_fallbacks(self):
        media = Media.objects.create(external_url="https://x.test/a.jpg", alt_text="متن رسانه")
        bare = Media.objects.create(external_url="https://x.test/b.jpg")
        out = render_html(
            f'<img src="/1.jpg" alt="" data-media-id="{media.pk}">'
            f'<img src="/2.jpg" data-media-id="{bare.pk}">'
            '<img src="/3.jpg" alt="دستی" loading="eager">'
            '<img src="/4.jpg" />',
            fallback_alt='عنوان "نوشته"',
        )
        a, b, c, d = imgs(out)
        self.assertIn('alt="متن رسانه"', a)
        self.assertIn('alt="عنوان &quot;نوشته&quot;"', b)
        self.assertIn('alt="دستی"', c)
        self.assertNotIn("eager", c)
        self.assertTrue(d.endswith("/>"))
        for tag in (a, b, c, d):
            self.assertEqual(tag.count('loading="lazy"'), 1, tag)
            self.assertEqual(tag.count("alt="), 1, tag)

    def test_post_html_uses_title_as_alt(self):
        post = Post(title="عنوان نوشته", content='<img src="/x.jpg">')
        self.assertIn('alt="عنوان نوشته"', post.html)
