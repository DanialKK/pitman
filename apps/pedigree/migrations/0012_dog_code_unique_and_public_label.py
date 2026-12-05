from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("pedigree", "0011_data_dog_codes"),
    ]

    operations = [
        # مرحلهٔ ۳: همه کد دارند؛ حالا اجباری و یکتا
        migrations.AlterField(
            model_name="dog",
            name="code",
            field=models.CharField(
                max_length=8, unique=True, editable=False, verbose_name="کد شناسایی",
                help_text="کد یکتای عمومی برای استعلام و رهگیری و QR؛ خودکار ساخته می‌شود و تغییر نمی‌کند.",
            ),
        ),
        migrations.AlterField(
            model_name="dog",
            name="is_public",
            field=models.BooleanField(
                default=False, verbose_name="نمایش عمومی (استعلام و رهگیری)",
                help_text="اگر فعال باشد، هرکس با کد شناسایی (یا اسکن QR) می‌تواند پروفایل عمومی این سگ را ببیند.",
            ),
        ),
    ]
