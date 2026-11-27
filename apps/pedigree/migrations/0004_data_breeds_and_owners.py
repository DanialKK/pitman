"""
مهاجرت داده:
 1) همهٔ «نژادها/انواع» قبلی زیر نژاد اصلی «پیت‌بول» می‌روند و هر سگ نژاد اصلی‌اش را می‌گیرد.
 2) مالک فعلی ثبت‌شده روی سگ (نام/تلفن/تاریخ فروش) به جدول سرپرست‌ها و سرپرستی‌ها منتقل می‌شود.
"""
from django.db import migrations


def forwards(apps, schema_editor):
    Breed = apps.get_model("pedigree", "Breed")
    Variety = apps.get_model("pedigree", "Variety")
    Dog = apps.get_model("pedigree", "Dog")
    Person = apps.get_model("pedigree", "Person")
    Ownership = apps.get_model("pedigree", "DogOwnership")

    if Variety.objects.exists() or Dog.objects.exists():
        pit, _ = Breed.objects.get_or_create(name="پیت‌بول", defaults={"name_en": "Pit Bull", "sort_order": 0})
        Variety.objects.filter(breed__isnull=True).update(breed=pit)
        for dog in Dog.objects.filter(breed__isnull=True, variety__isnull=False).select_related("variety"):
            Dog.objects.filter(pk=dog.pk).update(breed_id=dog.variety.breed_id)

    for dog in Dog.objects.exclude(current_owner_name=""):
        person, _ = Person.objects.get_or_create(
            full_name=dog.current_owner_name.strip(), phone=(dog.current_owner_phone or "").strip(),
        )
        kind = "sold" if dog.status == "sold" or dog.sold_on else "transferred"
        if not Ownership.objects.filter(dog=dog, to_date__isnull=True).exists():
            Ownership.objects.create(
                dog=dog, person=person, kind=kind,
                from_date=dog.sold_on or dog.created_at.date(),
            )


class Migration(migrations.Migration):
    dependencies = [("pedigree", "0003_breeds_roles_diseases_people")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
