from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("pedigree", "0009_variety_faq"),
    ]

    operations = [
        # مرحلهٔ ۱: ستون خالی و بدون یکتایی (تا سگ‌های موجود کد بگیرند)
        migrations.AddField(
            model_name="dog",
            name="code",
            field=models.CharField(max_length=8, null=True, editable=False, verbose_name="کد شناسایی"),
        ),
    ]
