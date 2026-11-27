from django.db import models


class TimeStampedModel(models.Model):
    """پایه‌ی همه‌ی مدل‌ها: زمان ساخت و آخرین ویرایش."""

    created_at = models.DateTimeField("زمان ثبت", auto_now_add=True)
    updated_at = models.DateTimeField("آخرین ویرایش", auto_now=True)

    class Meta:
        abstract = True


class KennelSettings(models.Model):
    """
    تنظیمات مجموعه (Singleton: همیشه فقط یک ردیف با pk=1).
    مجموعه خودش پرورش‌دهنده‌ی همه‌ی سگ‌هاست.
    """

    name = models.CharField("نام مجموعه", max_length=120, default="پیت من")
    name_en = models.CharField("نام انگلیسی", max_length=120, default="Pit Man", blank=True)
    phone = models.CharField("تلفن", max_length=30, blank=True)
    address = models.TextField("آدرس", blank=True)
    logo_url = models.URLField("لینک لوگو", max_length=1000, blank=True)
    default_generations = models.PositiveSmallIntegerField(
        "تعداد نسل پیش‌فرض شجره", default=4
    )

    class Meta:
        verbose_name = "تنظیمات مجموعه"
        verbose_name_plural = "تنظیمات مجموعه"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):  # Singleton قابل حذف نیست
        pass

    @classmethod
    def load(cls) -> "KennelSettings":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj
