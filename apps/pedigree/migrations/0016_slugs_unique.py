from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("pedigree", "0015_data_slugs"),
    ]

    operations = [
        migrations.AlterField(
            model_name="breed",
            name="slug",
            field=models.SlugField(allow_unicode=True, editable=False, max_length=100, unique=True, verbose_name="اسلاگ"),
        ),
        migrations.AlterField(
            model_name="dog",
            name="slug",
            field=models.SlugField(allow_unicode=True, editable=False, max_length=100, unique=True, verbose_name="اسلاگ"),
        ),
        migrations.AddConstraint(
            model_name="variety",
            constraint=models.UniqueConstraint(fields=("breed", "slug"), name="uniq_variety_slug_per_breed"),
        ),
    ]
