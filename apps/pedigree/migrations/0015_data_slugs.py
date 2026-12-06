from django.db import migrations

from apps.core.slugs import dog_slug, unique_scoped_slug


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
