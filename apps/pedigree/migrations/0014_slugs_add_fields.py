from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("pedigree", "0013_seo_fields"),
    ]

    operations = [
        migrations.AddField(
            model_name="breed",
            name="slug",
            field=models.SlugField(allow_unicode=True, default="", editable=False, max_length=100, verbose_name="اسلاگ"),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="variety",
            name="slug",
            field=models.SlugField(allow_unicode=True, default="", editable=False, max_length=100, verbose_name="اسلاگ"),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="dog",
            name="slug",
            field=models.SlugField(allow_unicode=True, default="", editable=False, max_length=100, verbose_name="اسلاگ"),
            preserve_default=False,
        ),
    ]
