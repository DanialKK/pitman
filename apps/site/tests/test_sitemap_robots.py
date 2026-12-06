from datetime import timedelta

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.blog.models import Category, Post
from apps.pedigree.models import Breed, Variety
from apps.pedigree.tests.factories import make_dog

BASE = "https://pitman.ir"


@override_settings(PUBLIC_BASE_URL=BASE)
class SitemapTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.breed = Breed.objects.create(name="پیت‌بول")
        cls.inactive_breed = Breed.objects.create(name="نژاد غیرفعال", is_active=False)
        cls.variety = Variety.objects.create(breed=cls.breed, name="APBT")
        cls.inactive_variety = Variety.objects.create(breed=cls.breed, name="غیرفعال", is_active=False)
        cls.pub_dog = make_dog("Rex", "M", is_public=True, breed=cls.breed)
        cls.priv_dog = make_dog("Hidden", "M", is_public=False, breed=cls.breed)
        cls.cat = Category.objects.create(name="آموزش", slug="training")
        cls.empty_cat = Category.objects.create(name="خالی", slug="empty-cat")
        cls.live = Post.objects.create(
            title="زنده", slug="live-post", status="published", published_at=timezone.now() - timedelta(hours=1),
        )
        cls.live.categories.add(cls.cat)
        cls.draft = Post.objects.create(title="پیش‌نویس", slug="draft-post", status="draft")

    def setUp(self):
        self.xml = self.client.get(reverse("sitemap")).content.decode()

    def test_includes_public_urls_with_base_domain(self):
        for path in (
            "/", "/contact/", "/rules/", "/articles/",
            reverse("site:breed_detail", args=[self.breed.slug]),
            reverse("site:variety_detail", args=[self.breed.slug, self.variety.slug]),
            reverse("site:dog_detail", args=[self.pub_dog.slug]),
            "/articles/live-post/",
            "/articles/category/training/",
        ):
            self.assertIn(f"<loc>{BASE}{path}</loc>", self.xml, path)
        self.assertIn("<lastmod>", self.xml)

    def test_excludes_private_and_non_public_urls(self):
        for path in (
            reverse("site:dog_detail", args=[self.priv_dog.slug]),
            "/articles/draft-post/",
            reverse("site:breed_detail", args=[self.inactive_breed.slug]),
            reverse("site:variety_detail", args=[self.breed.slug, self.inactive_variety.slug]),
            "/articles/category/empty-cat/",
            "/track/", "?q=", "?page=", "/dogs/", "/blog/",
        ):
            self.assertNotIn(path, self.xml, path)

    @override_settings(PUBLIC_BASE_URL="")
    def test_domain_from_request_when_base_unset(self):
        xml = self.client.get(reverse("sitemap")).content.decode()
        self.assertIn("<loc>http://testserver/rules/</loc>", xml)


class RobotsTests(TestCase):
    @override_settings(PUBLIC_BASE_URL=BASE)
    def test_robots_txt(self):
        r = self.client.get("/robots.txt")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r["Content-Type"].startswith("text/plain"))
        body = r.content.decode()
        self.assertIn(f"Sitemap: {BASE}/sitemap.xml", body)
        self.assertIn("User-agent: *", body)
        for p in ("/admin/", "/accounts/", "/messages/", "/comments/", "/api/", "/breeding/", "/events/",
                  "/reports/", "/track/", "/articles/menu-posts/", "/dashboard/", "/dogs/", "/breeds/$"):
            self.assertIn(f"Disallow: {p}\n", body, p)
        self.assertNotIn("Disallow: /breeds/\n", body)  # صفحات عمومی نژاد باید باز بمانند

    @override_settings(PUBLIC_BASE_URL="")
    def test_sitemap_line_uses_request_host(self):
        self.assertIn("Sitemap: http://testserver/sitemap.xml", self.client.get("/robots.txt").content.decode())
