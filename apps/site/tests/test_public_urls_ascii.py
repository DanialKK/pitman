import re
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.blog.models import Category, Post
from apps.pedigree.models import Breed, Variety
from apps.pedigree.tests.factories import make_dog


class PublicUrlsAreAsciiTests(TestCase):
    """Persian names must never leak into public URLs (slugs are English; QR/track codes are Latin)."""

    @classmethod
    def setUpTestData(cls):
        cls.breed = Breed.objects.create(name="نژاد فارسی")
        cls.variety = Variety.objects.create(breed=cls.breed, name="زیررده فارسی")
        cls.dog = make_dog("سگ فارسی", "M", is_public=True, breed=cls.breed, variety=cls.variety)
        cls.post = Post.objects.create(
            title="نوشتهٔ فارسی", content="<p>متن</p>", status="published",
            published_at=timezone.now() - timedelta(days=1),
        )
        cls.post.categories.set([Category.objects.create(name="دستهٔ فارسی")])

    def test_slugs_are_ascii(self):
        for slug in (self.breed.slug, self.variety.slug, self.dog.slug, self.post.slug):
            self.assertTrue(slug.isascii() and slug, slug)

    def test_sitemap_and_page_links_are_ascii(self):
        pages = [reverse("site:home"), reverse("site:dog_list"), reverse("site:blog_list"),
                 reverse("site:breed_detail", args=[self.breed.slug]),
                 reverse("site:variety_detail", args=[self.breed.slug, self.variety.slug]),
                 reverse("site:dog_detail", args=[self.dog.slug]),
                 reverse("site:post_detail", args=[self.post.slug])]
        for url in pages:
            html = self.client.get(url).content.decode()
            for href in re.findall(r'href="(/[^"]*)"', html):
                with self.subTest(page=url, href=href):
                    self.assertTrue(href.isascii(), href)
        sitemap = self.client.get(reverse("sitemap")).content.decode()
        for loc in re.findall(r"<loc>([^<]*)</loc>", sitemap):
            with self.subTest(loc=loc):
                self.assertTrue(loc.isascii(), loc)
