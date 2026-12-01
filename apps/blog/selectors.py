"""
کوئری‌های خواندنیِ عمومی وبلاگ — صفحه‌های سایت کاربر فقط از همین‌ها (و از post.html) استفاده کنند
تا فقط نوشته‌های «منتشرشده» دیده شوند.
"""
from django.db.models import Count, Q
from django.utils import timezone

from .models import Category, Post, PostSlugHistory, Tag


def live_posts():
    return (
        Post.objects.live()
        .select_related("cover", "cover__storage_config", "author")
        .prefetch_related("categories", "tags")
        .order_by("-is_featured", "-published_at")
    )


def posts_in_category(category_slug: str):
    category = Category.objects.filter(slug=category_slug).first()
    return (live_posts().in_category(category) if category else Post.objects.none()), category


def posts_with_tag(tag_slug: str):
    tag = Tag.objects.filter(slug=tag_slug).first()
    return (live_posts().filter(tags=tag) if tag else Post.objects.none()), tag


def get_live_post(slug: str):
    """(post, redirect_to_slug): اگر slug قدیمی بود، اسلاگ فعلی را برای ریدایرکت برمی‌گرداند."""
    post = live_posts().filter(slug=slug).first()
    if post:
        return post, None
    old = PostSlugHistory.objects.filter(slug=slug).select_related("post").first()
    if old and old.post.is_live:
        return old.post, old.post.slug
    return None, None


def categories_with_counts():
    now = timezone.now()
    live = Q(posts__status=Post.Status.PUBLISHED, posts__published_at__lte=now)
    return Category.objects.annotate(post_count=Count("posts", filter=live, distinct=True))


def related_posts(post: Post, limit: int = 3):
    cat_ids = list(post.categories.values_list("pk", flat=True))
    return live_posts().filter(categories__in=cat_ids).exclude(pk=post.pk).distinct()[:limit]
