from django.db import models

from apps.core.models import TimeStampedModel


class DogRegistration(TimeStampedModel):
    """شماره ثبت سگ در یک مرجع (داخلی یا خارجی). یک سگ می‌تواند چند ثبت داشته باشد."""

    dog = models.ForeignKey("pedigree.Dog", on_delete=models.CASCADE, related_name="registrations")
    registry = models.ForeignKey("pedigree.Registry", verbose_name="مرجع", on_delete=models.PROTECT, related_name="registrations")
    number = models.CharField("شماره ثبت", max_length=60)
    registered_on = models.DateField("تاریخ ثبت", null=True, blank=True)
    document_url = models.URLField("لینک مدرک", max_length=1000, blank=True)

    class Meta:
        verbose_name = "ثبت رسمی"
        verbose_name_plural = "ثبت‌های رسمی"
        constraints = [models.UniqueConstraint(fields=["registry", "number"], name="uniq_registry_number")]

    def __str__(self):
        return f"{self.registry}: {self.number}"


class DogTitle(TimeStampedModel):
    class Category(models.TextChoices):
        CONFORMATION = "conformation", "نمایشگاهی (فرم)"
        SPORT = "sport", "ورزشی (وزنه‌کشی، چابکی ...)"
        TEMPERAMENT = "temperament", "اخلاق / شهروندی"
        OTHER = "other", "سایر"

    dog = models.ForeignKey("pedigree.Dog", on_delete=models.CASCADE, related_name="titles")
    title = models.CharField("عنوان", max_length=120)
    category = models.CharField("دسته", max_length=14, choices=Category.choices, default=Category.OTHER)
    awarded_on = models.DateField("تاریخ کسب", null=True, blank=True)
    event_name = models.CharField("رویداد", max_length=150, blank=True)
    notes = models.TextField("توضیح", blank=True)

    class Meta:
        verbose_name = "عنوان"
        verbose_name_plural = "عناوین"
        ordering = ["-awarded_on", "title"]

    def __str__(self):
        return self.title
