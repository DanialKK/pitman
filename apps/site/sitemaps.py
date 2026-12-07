from types import SimpleNamespace
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from apps.blog.selectors import categories_with_counts, live_posts
from apps.pedigree.models import Breed, Variety
from apps.pedigree.selectors import public_dogs

# آدرس‌ها عمداً با مسیرهای عمومی `site:` ساخته می‌شوند؛ get_absolute_url مدل‌ها به پنل اشاره می‌کند.


class PublicSitemap(Sitemap):
    """دامنه از PUBLIC_BASE_URL (اگر تنظیم شده)، وگرنه از خود درخواست."""

    def get_urls(self, page=1, site=None, protocol=None):
        base = settings.PUBLIC_BASE_URL
        if base:
            parts = urlsplit(base)
            site, protocol = SimpleNamespace(domain=parts.netloc), parts.scheme
        return super().get_urls(page=page, site=site, protocol=protocol)


class StaticSitemap(PublicSitemap):
    def items(self):
        return ["site:home", "site:contact", "site:rules", "site:dog_list", "site:blog_list"]

    def location(self, item):
        return reverse(item)


class BreedSitemap(PublicSitemap):
    def items(self):
        return Breed.objects.filter(is_active=True)

    def location(self, obj):
        return reverse("site:breed_detail", args=[obj.slug])

    def lastmod(self, obj):
        return obj.updated_at


class VarietySitemap(PublicSitemap):
    def items(self):
        return Variety.objects.filter(is_active=True, breed__is_active=True).select_related("breed")

    def location(self, obj):
        return reverse("site:variety_detail", args=[obj.breed.slug, obj.slug])

    def lastmod(self, obj):
        return obj.updated_at


class DogSitemap(PublicSitemap):
    def items(self):
        return public_dogs()

    def location(self, obj):
        return reverse("site:dog_detail", args=[obj.slug])

    def lastmod(self, obj):
        return obj.updated_at


class PostSitemap(PublicSitemap):
    def items(self):
        return live_posts()

    def location(self, obj):
        return reverse("site:post_detail", args=[obj.slug])

    def lastmod(self, obj):
        return obj.updated_at or obj.published_at


class CategorySitemap(PublicSitemap):
    def items(self):
        return categories_with_counts().filter(post_count__gt=0)

    def location(self, obj):
        return reverse("site:blog_category", args=[obj.slug])

    def lastmod(self, obj):
        return obj.updated_at


sitemaps = {
    "static": StaticSitemap,
    "breeds": BreedSitemap,
    "varieties": VarietySitemap,
    "dogs": DogSitemap,
    "posts": PostSitemap,
    "categories": CategorySitemap,
}
