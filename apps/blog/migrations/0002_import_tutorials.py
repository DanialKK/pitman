"""
انتقال «آموزش‌های» قدیمی (apps.tutorials) به «وبلاگ»:
 - هر مطلب → یک نوشته‌ی منتشرشده/پیش‌نویس در دستهٔ «آموزش»
 - فیلم آپلودی → رسانهٔ کتابخانه (همان فایل، همان backend)
 - فیلم لینکی → iframe یا ویدیو یا لینک، با همان قواعد امنیتی (embed فقط از دامنه‌های مجاز)
 - توضیح قدیمی (متن ساده) → پاراگراف‌ها
فایل‌ها جابه‌جا نمی‌شوند؛ داده‌ی قدیمی حذف نمی‌شود.
"""
import re
from html import escape

from django.db import migrations
from django.utils import timezone

DEFAULT_CATEGORY = "آموزش"


def _slug(text: str, taken: set, fallback: str) -> str:
    base = re.sub(r"[^\w\u0600-\u06FF-]+", "-", (text or "").strip().lower(), flags=re.UNICODE).strip("-")[:190] or fallback
    slug, n = base, 1
    while slug in taken:
        n += 1
        slug = f"{base}-{n}"
    taken.add(slug)
    return slug


def _embed(url: str):
    """(kind, src) با همان منطق اپ وبلاگ."""
    from apps.blog.video import resolve_video

    r = resolve_video(url)
    return r["kind"], r["src"]


def forwards(apps, schema_editor):
    Tutorial = apps.get_model("tutorials", "Tutorial")
    Post = apps.get_model("blog", "Post")
    Category = apps.get_model("blog", "Category")
    Media = apps.get_model("blog", "Media")

    if not Tutorial.objects.exists():
        return

    category, _ = Category.objects.get_or_create(name=DEFAULT_CATEGORY, defaults={"slug": "tutorials"})
    taken = set(Post.objects.values_list("slug", flat=True))

    for t in Tutorial.objects.all().order_by("id"):
        paragraphs = [p.strip() for p in (t.description or "").split("\n") if p.strip()]
        html = "".join(f"<p>{escape(p)}</p>" for p in paragraphs)

        if t.video_file:
            media = Media.objects.create(
                kind="video", file=t.video_file.name, storage_config_id=t.storage_config_id,
                title=t.title[:200], mime_type="video/mp4",
            )
            html += (f'<figure class="blog-video"><div class="blog-video__frame">'
                     f'<video controls preload="metadata" data-media-id="{media.pk}"></video></div></figure>')
        elif t.video_url:
            kind, src = _embed(t.video_url)
            if kind == "iframe":
                html += (f'<figure class="blog-video"><div class="blog-video__frame">'
                         f'<iframe src="{escape(src)}" title="{escape(t.title)}" allowfullscreen loading="lazy"></iframe>'
                         f'</div></figure>')
            elif kind == "video":
                html += (f'<figure class="blog-video"><div class="blog-video__frame">'
                         f'<video controls preload="metadata" src="{escape(src)}"></video></div></figure>')
            else:
                html += f'<p><a href="{escape(src)}" target="_blank" rel="noopener noreferrer">مشاهدهٔ ویدیو در سایت مبدأ</a></p>'

        post = Post.objects.create(
            title=t.title[:200],
            slug=_slug(t.title, taken, "tutorial"),
            excerpt=(paragraphs[0] if paragraphs else t.title)[:500],
            content=html,
            content_plain=" ".join(paragraphs),
            word_count=len(" ".join(paragraphs).split()),
            status="published" if t.is_published else "draft",
            published_at=timezone.make_aware(timezone.datetime.combine(t.published_on, timezone.datetime.min.time())) if t.published_on else None,
        )
        post.categories.add(category)


class Migration(migrations.Migration):
    dependencies = [
        ("blog", "0001_initial"),
        ("tutorials", "0002_legacy_meta"),
    ]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
