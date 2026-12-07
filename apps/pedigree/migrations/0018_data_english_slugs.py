import re

from django.db import migrations
from django.utils.text import slugify

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def _ascii(value, max_length=100):
    slug = slugify(value or "").replace("_", "-")
    slug = re.sub(r"-{2,}", "-", slug).strip("-")
    return slug[:max_length].strip("-")


def _unique(model, base, pk, max_length, taken_extra=None, **scope):
    candidate, n = base, 1
    while (model.objects.filter(slug=candidate, **scope).exclude(pk=pk).exists()
           or (taken_extra and taken_extra(candidate))):
        n += 1
        suffix = f"-{n}"
        candidate = f"{base[: max_length - len(suffix)]}{suffix}"
    return candidate


def regenerate(apps, schema_editor):
    """اسلاگ‌های غیرانگلیسی (یا نامعتبر) را یک‌بار بازسازی می‌کند؛ بدون تاریخچه و بدون ریدایرکت."""
    Breed = apps.get_model("pedigree", "Breed")
    Variety = apps.get_model("pedigree", "Variety")
    Dog = apps.get_model("pedigree", "Dog")
    Post = apps.get_model("blog", "Post")
    History = apps.get_model("blog", "PostSlugHistory")
    Category = apps.get_model("blog", "Category")
    Tag = apps.get_model("blog", "Tag")

    def bad(slug, reserved=()):
        return not SLUG_RE.match(slug or "") or slug in reserved

    for b in Breed.objects.order_by("pk"):
        if bad(b.slug, {"dog"}):
            base = _ascii(b.name_en)
            if not base or base == "dog":
                base = f"breed-{b.pk}"
            Breed.objects.filter(pk=b.pk).update(slug=_unique(Breed, base, b.pk, 100))
    for v in Variety.objects.order_by("pk"):
        if bad(v.slug):
            base = _ascii(v.name_en) or f"variety-{v.pk}"
            Variety.objects.filter(pk=v.pk).update(slug=_unique(Variety, base, v.pk, 100, breed_id=v.breed_id))
    for d in Dog.objects.order_by("pk").iterator():
        if bad(d.slug):
            Dog.objects.filter(pk=d.pk).update(slug=_unique(Dog, f"dog-{d.code.lower()}", d.pk, 100))

    for h in History.objects.all():
        if bad(h.slug):
            h.delete()
    for p in Post.objects.order_by("pk"):
        if bad(p.slug):
            taken = lambda c, pk=p.pk: History.objects.filter(slug=c).exclude(post_id=pk).exists()
            Post.objects.filter(pk=p.pk).update(slug=_unique(Post, f"post-{p.pk}", p.pk, 200, taken))
    for c in Category.objects.order_by("pk"):
        if bad(c.slug):
            Category.objects.filter(pk=c.pk).update(slug=_unique(Category, f"category-{c.pk}", c.pk, 150))
    for t in Tag.objects.order_by("pk"):
        if bad(t.slug):
            Tag.objects.filter(pk=t.pk).update(slug=_unique(Tag, f"tag-{t.pk}", t.pk, 100))


class Migration(migrations.Migration):

    dependencies = [
        ("pedigree", "0017_english_slugs"),
        ("blog", "0004_english_slugs"),
    ]

    operations = [
        migrations.RunPython(regenerate, migrations.RunPython.noop),
    ]
