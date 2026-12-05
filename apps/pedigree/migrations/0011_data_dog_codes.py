import secrets

from django.db import migrations

# نسخهٔ مستقل از سرویس (مایگریشن نباید به کد آیندهٔ پروژه وابسته باشد)
ALPHABET = "ACDEFGHJKMNPQRTUVWXY234679"


def fill_codes(apps, schema_editor):
    Dog = apps.get_model("pedigree", "Dog")
    used = set(Dog.objects.exclude(code__isnull=True).values_list("code", flat=True))
    for dog in Dog.objects.filter(code__isnull=True).order_by("pk"):
        while True:
            code = "".join(secrets.choice(ALPHABET) for _ in range(8))
            if code not in used:
                used.add(code)
                break
        Dog.objects.filter(pk=dog.pk).update(code=code)


class Migration(migrations.Migration):

    dependencies = [
        ("pedigree", "0010_dog_code"),
    ]

    operations = [
        migrations.RunPython(fill_codes, migrations.RunPython.noop),
    ]
