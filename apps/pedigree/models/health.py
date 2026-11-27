from django.db import models

from apps.core.models import TimeStampedModel


class HealthRecord(TimeStampedModel):
    """نتیجهٔ یک آزمایش سلامت یا تست ژنتیک."""

    class Result(models.TextChoices):
        CLEAR = "clear", "سالم / پاک"
        NORMAL = "normal", "نرمال"
        CARRIER = "carrier", "ناقل"
        ABNORMAL = "abnormal", "غیرنرمال"
        AFFECTED = "affected", "مبتلا"
        PENDING = "pending", "در انتظار نتیجه"
        UNKNOWN = "unknown", "نامشخص"

    RISKY = ("carrier", "abnormal", "affected")

    dog = models.ForeignKey("pedigree.Dog", on_delete=models.CASCADE, related_name="health_records")
    test_type = models.ForeignKey("pedigree.HealthTestType", verbose_name="نوع آزمایش", on_delete=models.PROTECT, related_name="records")
    result = models.CharField("نتیجه", max_length=10, choices=Result.choices, default=Result.PENDING)
    grade = models.CharField("درجه / امتیاز", max_length=40, blank=True, help_text="مثلاً درجهٔ لگن یا امتیاز گزارش")
    tested_on = models.DateField("تاریخ آزمایش", null=True, blank=True)
    lab = models.CharField("آزمایشگاه / دامپزشک", max_length=150, blank=True)
    document_url = models.URLField("لینک مدرک", max_length=1000, blank=True)
    notes = models.TextField("توضیح", blank=True)

    class Meta:
        verbose_name = "سابقهٔ سلامت"
        verbose_name_plural = "سوابق سلامت"
        ordering = ["-tested_on", "-id"]

    def __str__(self):
        return f"{self.test_type}: {self.get_result_display()}"

    @property
    def is_risky(self):
        return self.result in self.RISKY


class MedicalEvent(TimeStampedModel):
    """واکسن، کرم‌کشی، ویزیت، جراحی، آسیب ... + موعد بعدی برای یادآوری."""

    class Kind(models.TextChoices):
        VACCINE = "vaccine", "واکسن"
        DEWORM = "deworm", "ضدانگل / کرم‌کشی"
        VISIT = "visit", "ویزیت دامپزشک"
        SURGERY = "surgery", "جراحی"
        INJURY = "injury", "آسیب / بیماری"
        OTHER = "other", "سایر"

    dog = models.ForeignKey("pedigree.Dog", on_delete=models.CASCADE, related_name="medical_events")
    kind = models.CharField("نوع", max_length=10, choices=Kind.choices, default=Kind.VACCINE)
    title = models.CharField("عنوان", max_length=150, help_text="مثلاً: واکسن هاری، DHPP")
    performed_on = models.DateField("تاریخ انجام")
    next_due = models.DateField("موعد بعدی", null=True, blank=True)
    vet = models.CharField("دامپزشک / کلینیک", max_length=150, blank=True)
    notes = models.TextField("توضیح", blank=True)

    class Meta:
        verbose_name = "رویداد درمانی"
        verbose_name_plural = "رویدادهای درمانی"
        ordering = ["-performed_on", "-id"]

    def __str__(self):
        return self.title


class WeightLog(TimeStampedModel):
    dog = models.ForeignKey("pedigree.Dog", on_delete=models.CASCADE, related_name="weight_logs")
    measured_on = models.DateField("تاریخ")
    weight_kg = models.DecimalField("وزن (کیلوگرم)", max_digits=5, decimal_places=1)
    notes = models.CharField("توضیح", max_length=200, blank=True)

    class Meta:
        verbose_name = "ثبت وزن"
        verbose_name_plural = "ثبت‌های وزن"
        ordering = ["-measured_on", "-id"]

    def __str__(self):
        return f"{self.weight_kg} kg"


class DogDisease(TimeStampedModel):
    """بیماری‌ای که یک سگ دارد/داشته (از فهرست Disease انتخاب می‌شود)."""

    class Status(models.TextChoices):
        ACTIVE = "active", "فعال"
        CHRONIC = "chronic", "مزمن / تحت کنترل"
        SUSPECTED = "suspected", "مشکوک"
        RECOVERED = "recovered", "بهبودیافته"

    class Severity(models.TextChoices):
        MILD = "mild", "خفیف"
        MODERATE = "moderate", "متوسط"
        SEVERE = "severe", "شدید"

    CURRENT = ("active", "chronic")

    dog = models.ForeignKey("pedigree.Dog", on_delete=models.CASCADE, related_name="diseases")
    disease = models.ForeignKey("pedigree.Disease", verbose_name="بیماری", on_delete=models.PROTECT, related_name="dog_records")
    status = models.CharField("وضعیت", max_length=10, choices=Status.choices, default=Status.ACTIVE)
    severity = models.CharField("شدت", max_length=10, choices=Severity.choices, blank=True)
    diagnosed_on = models.DateField("تاریخ تشخیص", null=True, blank=True)
    resolved_on = models.DateField("تاریخ بهبود", null=True, blank=True)
    vet = models.CharField("دامپزشک / کلینیک", max_length=150, blank=True)
    document_url = models.URLField("لینک مدرک", max_length=1000, blank=True)
    notes = models.TextField("توضیح و درمان", blank=True)

    class Meta:
        verbose_name = "بیماری سگ"
        verbose_name_plural = "بیماری‌های سگ"
        ordering = ["-diagnosed_on", "-id"]

    def __str__(self):
        return f"{self.disease} ({self.get_status_display()})"

    @property
    def is_current(self):
        return self.status in self.CURRENT

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.diagnosed_on and self.resolved_on and self.resolved_on < self.diagnosed_on:
            raise ValidationError({"resolved_on": "تاریخ بهبود قبل از تشخیص است."})
