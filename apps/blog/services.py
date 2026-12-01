"""منطق وبلاگ (بدون وابستگی به قالب/ویو؛ قابل استفاده در سایت و API بعدی)."""
from __future__ import annotations

import re

from django.core.exceptions import ValidationError
from django.db import transaction

from . import sanitize
from .models import Category, Media, Post, PostRevision, Tag
from .models.post import MAX_REVISIONS

_SPLIT = re.compile(r"[,\u060c;\u061b\n]+")


def parse_tags(text: str) -> list[str]:
    """«سگ، تغذیه, توله» → ['سگ', 'تغذیه', 'توله'] (بدون تکراری، حداکثر ۲۰ برچسب)."""
    seen, out = set(), []
    for part in _SPLIT.split(text or ""):
        name = re.sub(r"\s+", " ", part).strip()[:80]
        key = name.casefold()
        if name and key not in seen:
            seen.add(key)
            out.append(name)
    return out[:20]


def apply_tags(post: Post, text: str) -> None:
    tags = []
    for name in parse_tags(text):
        tag = Tag.objects.filter(name__iexact=name).first() or Tag.objects.create(name=name)
        tags.append(tag)
    post.tags.set(tags)


def tags_as_text(post: Post) -> str:
    return "، ".join(t.name for t in post.tags.all())


_PATH_RE = re.compile(r"blog/\d{4}/\d{2}/[0-9a-f]{32}\.[a-z0-9]{2,5}", re.I)
_MEDIA_TAG = re.compile(r"<(?:img|video|source)\b[^<>]*>", re.I)


def attach_media_ids(html: str) -> str:
    """
    آدرس رسانه‌های کتابخانه‌ای که ویرایشگر بدون data-media-id گذاشته (مثلاً عکسِ آپلودشده) را
    از روی مسیر فایل پیدا می‌کند و شناسه را اضافه می‌کند تا آدرس هنگام نمایش از backend فعلی ساخته شود.
    """
    if not html or "<" not in html:
        return html
    tags = [t for t in _MEDIA_TAG.findall(html) if "data-media-id" not in t]
    wanted = {}
    for tag in tags:
        m = re.search(r'\bsrc="([^"]*)"', tag)
        path = _PATH_RE.search(m.group(1)) if m else None
        if path:
            wanted[tag] = path.group(0)
    if not wanted:
        return html
    by_path = dict(Media.objects.filter(file__in=set(wanted.values())).values_list("file", "pk"))

    def add(match: re.Match) -> str:
        tag = match.group(0)
        path = wanted.get(tag)
        pk = by_path.get(path)
        return re.sub(r"\s*/?>$", lambda m: f' data-media-id="{pk}"{m.group(0).lstrip()}', tag, count=1) if pk else tag

    return _MEDIA_TAG.sub(add, html)


def create_media(uploaded, user=None, *, title: str = "", alt_text: str = "", caption: str = "") -> Media:
    """یک فایل آپلودی را در کتابخانه می‌سازد (اعتبارسنجی کامل). در خطا ValidationError."""
    media = Media(file=uploaded, title=title, alt_text=alt_text, caption=caption, uploaded_by=user)
    media.full_clean()
    media.save()
    return media


def create_media_from_url(url: str, user=None, *, title: str = "", alt_text: str = "") -> Media:
    media = Media(external_url=url.strip(), title=title, alt_text=alt_text, uploaded_by=user)
    media.full_clean()
    media.save()
    return media


def sync_media(post: Post) -> None:
    """رسانه‌هایی که در متن استفاده شده‌اند (data-media-id) برای ردیابی استفاده."""
    ids = sanitize.extract_media_ids(post.content)
    post.media.set(Media.objects.filter(pk__in=ids)) if ids else post.media.clear()


def snapshot(post: Post) -> PostRevision | None:
    """اگر عنوان/متن کوتاه/متن کامل نسبت به آخرین نسخه تغییر کرده، نسخهٔ جدید می‌سازد."""
    last = post.revisions.first()
    if last and (last.title, last.excerpt, last.content) == (post.title, post.excerpt, post.content):
        return None
    rev = PostRevision.objects.create(
        post=post, title=post.title, excerpt=post.excerpt, content=post.content, created_by=post.last_edited_by,
    )
    extra = list(post.revisions.values_list("pk", flat=True)[MAX_REVISIONS:])
    if extra:
        PostRevision.objects.filter(pk__in=extra).delete()
    return rev


@transaction.atomic
def restore_revision(post: Post, revision: PostRevision, user=None) -> Post:
    if revision.post_id != post.pk:
        raise ValueError("این نسخه متعلق به این نوشته نیست.")
    post.title, post.excerpt, post.content = revision.title, revision.excerpt, revision.content
    post.last_edited_by = user
    post.save()
    return post


def trash(post: Post, user=None) -> None:
    post.last_edited_by = user
    post.status = Post.Status.TRASHED
    post.is_featured = False
    post.save()


def restore_from_trash(post: Post, user=None) -> None:
    """مثل وردپرس: از زباله‌دان به «پیش‌نویس» برمی‌گردد."""
    post.last_edited_by = user
    post.status = Post.Status.DRAFT
    post.save()


def reassign_and_delete_category(category: Category) -> int:
    """دسته حذف می‌شود؛ نوشته‌هایی که فقط همین دسته را داشتند به دستهٔ پیش‌فرض می‌روند. تعداد نوشته‌ی منتقل‌شده را برمی‌گرداند."""
    if category.is_default:
        raise ValueError("دستهٔ پیش‌فرض حذف نمی‌شود.")
    default = Category.get_default()
    moved = 0
    with transaction.atomic():
        for post in Post.objects.filter(categories=category):
            post.categories.remove(category)
            if not post.categories.exists():
                post.categories.add(default)
                moved += 1
        category.children.update(parent=category.parent)  # زیردسته‌ها یک سطح بالا می‌روند
        category.delete()
    return moved
