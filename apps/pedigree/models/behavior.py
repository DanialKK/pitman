"""
اخلاق و شخصیت.

همه چیز برای ارزیابی مسئولانهٔ رفتار و ایمنی ثبت می‌شود: انرژی، قابلیت آموزش،
رفتار با غریبه/کودک/سگ‌های دیگر، سطح پرخاشگری، حفاظت‌گری و ... .
مقیاس همه‌ی امتیازها ۱ تا ۵ است (۱ = خیلی کم، ۵ = خیلی زیاد).
"""
from django.db import models

from apps.core.models import TimeStampedModel

SCALE = [(1, "۱ — خیلی کم"), (2, "۲ — کم"), (3, "۳ — متوسط"), (4, "۴ — زیاد"), (5, "۵ — خیلی زیاد")]


def _rating(label, help_text=""):
    return models.PositiveSmallIntegerField(label, choices=SCALE, null=True, blank=True, help_text=help_text)


class TemperamentProfile(TimeStampedModel):
    dog = models.OneToOneField("pedigree.Dog", on_delete=models.CASCADE, related_name="temperament")

    # امتیازها (۱ تا ۵)
    energy_level = _rating("سطح انرژی")
    trainability = _rating("قابلیت آموزش‌پذیری")
    confidence = _rating("اعتمادبه‌نفس")
    stranger_friendliness = _rating("مهربانی با غریبه‌ها")
    child_friendliness = _rating("سازگاری با کودکان")
    dog_sociability = _rating("اجتماعی بودن با سگ‌های دیگر")
    dog_aggression = _rating("پرخاشگری نسبت به سگ‌ها", "۱ = هرگز، ۵ = بسیار زیاد")
    human_aggression = _rating("پرخاشگری نسبت به انسان", "۱ = هرگز، ۵ = بسیار زیاد")
    prey_drive = _rating("غریزهٔ شکار (حیوانات کوچک)")
    protectiveness = _rating("حفاظت‌گری")
    handling_tolerance = _rating("تحمل لمس و معاینه")
    separation_anxiety = _rating("اضطراب جدایی")
    barking = _rating("پر‌صدایی (پارس)")

    # متن آزاد
    personality_summary = models.TextField("شخصیت (توضیح کلی)", blank=True)
    likes = models.TextField("علاقه‌ها و چیزهایی که دوست دارد", blank=True)
    dislikes_triggers = models.TextField("چیزهایی که اذیتش می‌کند / محرک‌ها", blank=True)
    behavior_notes = models.TextField("یادداشت رفتاری", blank=True)
    training_notes = models.TextField("آموزش‌ها و فرمان‌ها", blank=True)
    incident_log = models.TextField(
        "سابقهٔ حادثه (گازگرفتن / درگیری)", blank=True,
        help_text="برای ایمنی و تصمیم جفت‌گیری؛ تاریخ و شرح کوتاه.",
    )

    # برچسب‌ها و علاقه‌مندی‌های قابل تعریف توسط مدیر
    personality_tags = models.ManyToManyField("pedigree.PersonalityTag", verbose_name="برچسب‌های شخصیت", blank=True, related_name="profiles")
    interests = models.ManyToManyField("pedigree.Interest", verbose_name="علاقه‌مندی‌ها", blank=True, related_name="profiles")

    last_assessed_on = models.DateField("آخرین ارزیابی", null=True, blank=True)
    assessed_by = models.CharField("ارزیاب", max_length=120, blank=True)

    RATING_FIELDS = [
        "energy_level", "trainability", "confidence", "stranger_friendliness",
        "child_friendliness", "dog_sociability", "dog_aggression", "human_aggression",
        "prey_drive", "protectiveness", "handling_tolerance", "separation_anxiety", "barking",
    ]

    class Meta:
        verbose_name = "پروفایل اخلاق"
        verbose_name_plural = "پروفایل‌های اخلاق"

    def __str__(self):
        return f"اخلاق {self.dog}"

    def rating_rows(self):
        """[(label, value)] برای نمایش در قالب."""
        return [(self._meta.get_field(f).verbose_name, getattr(self, f)) for f in self.RATING_FIELDS]


class TemperamentTest(TimeStampedModel):
    """تست‌های رسمی اخلاق (مثلاً ATTS یا تست داخلی)؛ سوابق متعدد."""

    class Result(models.TextChoices):
        PASSED = "passed", "قبول"
        FAILED = "failed", "مردود"
        PARTIAL = "partial", "مشروط / ناقص"
        PENDING = "pending", "در انتظار"

    dog = models.ForeignKey("pedigree.Dog", on_delete=models.CASCADE, related_name="temperament_tests")
    test_name = models.CharField("نام تست", max_length=150)
    tested_on = models.DateField("تاریخ")
    result = models.CharField("نتیجه", max_length=8, choices=Result.choices, default=Result.PENDING)
    score = models.CharField("امتیاز", max_length=40, blank=True)
    evaluator = models.CharField("ارزیاب", max_length=120, blank=True)
    document_url = models.URLField("لینک مدرک", max_length=1000, blank=True)
    notes = models.TextField("توضیح", blank=True)

    class Meta:
        verbose_name = "تست اخلاق"
        verbose_name_plural = "تست‌های اخلاق"
        ordering = ["-tested_on", "-id"]

    def __str__(self):
        return self.test_name
