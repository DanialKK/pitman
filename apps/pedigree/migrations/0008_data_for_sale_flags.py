"""سگ‌هایی که قبلاً «توله — برای فروش» ثبت شده بودند، حالا «قابل فروش» هم هستند."""
from django.db import migrations


def forwards(apps, schema_editor):
    Dog = apps.get_model("pedigree", "Dog")
    Dog.objects.filter(role="puppy_for_sale", status="in_kennel").update(for_sale=True)


class Migration(migrations.Migration):
    dependencies = [("pedigree", "0007_litter_details_for_sale")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
