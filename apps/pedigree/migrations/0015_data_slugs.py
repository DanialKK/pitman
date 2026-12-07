import secrets
import string

from django.db import migrations
from django.utils.text import slugify

_ALPHABET = string.ascii_lowercase + string.digits


def base_slug(value, fallback, max_length=100):
    slug = slugify(value or "", allow_unicode=True)[:max_length].strip("-_") or fallback
    return f"n-{slug}" if slug.isdigit() else slug


def unique_scoped_slug(model, value, *, fallback, max_length=100, **scope):
    base = base_slug(value, fallback, max_length)
    candidate, n = base, 1
    while model.objects.filter(slug=candidate, **scope).exists():
        n += 1
        suffix = f"-{n}"
        candidate = f"{base[: max_length - len(suffix)]}{suffix}"
    return candidate


def dog_slug(model, name, max_length=100):
    base = base_slug(name, "dog", max_length - 5).rstrip("-")
    while True:
        candidate = f"{base}-{''.join(secrets.choice(_ALPHABET) for _ in range(4))}"
        if not model.objects.filter(slug=candidate).exists():
            return candidate


def backfill(apps, schema_editor):
    """اسلاگ سطرهای موجود را یک‌بار می‌سازد (به ترتیب pk تا نتیجه قابل پیش‌بینی باشد)."""
    Breed = apps.get_model("pedigree", "Breed")
    Variety = apps.get_model("pedigree", "Variety")
    Dog = apps.get_model("pedigree", "Dog")
    for b in Breed.objects.filter(slug="").order_by("pk"):
        slug = unique_scoped_slug(Breed, b.name, fallback="breed")
        Breed.objects.filter(pk=b.pk).update(slug=slug)
    for v in Variety.objects.filter(slug="").order_by("pk"):
        slug = unique_scoped_slug(Variety, v.name, fallback="variety", breed_id=v.breed_id)
        Variety.objects.filter(pk=v.pk).update(slug=slug)
    for d in Dog.objects.filter(slug="").order_by("pk").iterator():
        Dog.objects.filter(pk=d.pk).update(slug=dog_slug(Dog, d.name))


class Migration(migrations.Migration):

    dependencies = [
        ("pedigree", "0014_slugs_add_fields"),
    ]

    operations = [
        migrations.RunPython(backfill, migrations.RunPython.noop),
    ]
