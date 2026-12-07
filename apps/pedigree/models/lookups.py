"""
لیست‌های پایه (Lookup) — همه توسط مدیر از پنل قابل افزودن/ویرایش هستند.
مثلاً مدیر می‌تواند نژاد «ردنوز» یا «میکس با تریر» یا هر خط خونی جدیدی اضافه کند
و هنگام ساخت پروفایل سگ انتخابش کند.
"""
from django.db import models

from apps.core.models import TimeStampedModel
from apps.core.slugs import (
    RESERVED_BREED_SLUGS, SLUG_UNIQUE, EnglishSlugField, assign_slug, finish_id_slug, validate_breed_slug,
    validate_english_slug,
)


class LookupBase(TimeStampedModel):
    name = models.CharField("نام", max_length=120, unique=True)
    name_en = models.CharField("نام انگلیسی", max_length=120, blank=True)
    description = models.TextField("توضیح", blank=True)
    is_active = models.BooleanField("فعال", default=True)
    sort_order = models.PositiveSmallIntegerField("ترتیب نمایش", default=0)

    class Meta:
        abstract = True
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name


class Breed(LookupBase):
    """نژاد (مثلاً پیت‌بول، دوبرمن). زیررده‌های هر نژاد در Variety هستند و جدا تعریف می‌شوند."""

    slug = EnglishSlugField("اسلاگ", max_length=100, unique=True, validators=[validate_english_slug, validate_breed_slug])

    meta_title = models.CharField(
        "عنوان سئو", max_length=70, blank=True,
        help_text="عنوان سئو (۵۰ تا ۶۰ نویسه). خالی = نام به‌کار می‌رود.",
    )
    meta_description = models.CharField(
        "توضیح سئو", max_length=200, blank=True,
        help_text="توضیح سئو (۱۴۰ تا ۱۶۰ نویسه). خالی = از توضیح خودکار استفاده می‌شود.",
    )

    class Meta(LookupBase.Meta):
        verbose_name = "نژاد"
        verbose_name_plural = "نژادها"

    def save(self, *args, **kwargs):
        # خالی: از name_en (ASCII) وگرنه breed-<id>؛ با تغییر نام عوض نمی‌شود
        needs_id = assign_slug(self, prefix="breed", source=self.name_en, reserved=RESERVED_BREED_SLUGS)
        super().save(*args, **kwargs)
        if needs_id:
            finish_id_slug(self, prefix="breed")


class Variety(LookupBase):
    """زیررده‌ی یک نژاد: برای پیت‌بول مثلاً APBT، بولی، ردنوز؛ برای دوبرمن اروپایی، آمریکایی ..."""

    breed = models.ForeignKey(
        "pedigree.Breed", verbose_name="نژاد",
        on_delete=models.PROTECT, related_name="varieties",
    )
    name = models.CharField("نام", max_length=120)
    slug = EnglishSlugField("اسلاگ", max_length=100)
    is_mix = models.BooleanField("میکس است", default=False)

    meta_title = models.CharField(
        "عنوان سئو", max_length=70, blank=True,
        help_text="عنوان سئو (۵۰ تا ۶۰ نویسه). خالی = نام به‌کار می‌رود.",
    )
    meta_description = models.CharField(
        "توضیح سئو", max_length=200, blank=True,
        help_text="توضیح سئو (۱۴۰ تا ۱۶۰ نویسه). خالی = از توضیح خودکار استفاده می‌شود.",
    )

    class Meta(LookupBase.Meta):
        verbose_name = "زیررده"
        verbose_name_plural = "زیررده‌ها"
        ordering = ["breed__sort_order", "breed__name", "sort_order", "name"]
        constraints = [
            models.UniqueConstraint(fields=["breed", "name"], name="uniq_variety_per_breed"),
            models.UniqueConstraint(fields=["breed", "slug"], name="uniq_variety_slug_per_breed",
                                    violation_error_message=SLUG_UNIQUE),
        ]

    def save(self, *args, **kwargs):
        # خالی: از name_en (ASCII) وگرنه variety-<id>؛ با تغییر نام عوض نمی‌شود
        scope = {"breed_id": self.breed_id}
        needs_id = assign_slug(self, prefix="variety", source=self.name_en, **scope)
        super().save(*args, **kwargs)
        if needs_id:
            finish_id_slug(self, prefix="variety", **scope)

    # ترتیب فیلدها در فرم لیست پایه: اول نژاد، بعد نام زیررده
    FORM_FIELDS = ["breed", "name", "name_en", "slug", "description", "is_mix", "sort_order", "is_active",
                   "meta_title", "meta_description"]

    @property
    def list_context(self):
        return self.breed.name if self.breed_id else ""

    def full_label(self):
        return f"{self.breed.name} — {self.name}"


class Bloodline(LookupBase):
    """خط خون (اختیاری، توسط مدیر تعریف می‌شود)."""

    class Meta(LookupBase.Meta):
        verbose_name = "خط خون"
        verbose_name_plural = "خط‌های خون"


class CoatColor(LookupBase):
    hex_code = models.CharField("کد رنگ (اختیاری)", max_length=7, blank=True)

    class Meta(LookupBase.Meta):
        verbose_name = "رنگ مو"
        verbose_name_plural = "رنگ‌های مو"


class Registry(LookupBase):
    """مرجع ثبت. ممکن است خالی بماند؛ برای سگ‌های وارداتی ثبت خارجی اضافه می‌شود."""

    country = models.CharField("کشور", max_length=60, blank=True)
    website = models.URLField("وب‌سایت", blank=True)

    class Meta(LookupBase.Meta):
        verbose_name = "مرجع ثبت"
        verbose_name_plural = "مراجع ثبت"


class HealthTestType(LookupBase):
    class Category(models.TextChoices):
        ORTHO = "ortho", "ارتوپدی (مفصل)"
        CARDIAC = "cardiac", "قلب"
        ENDOCRINE = "endocrine", "غدد (تیروئید)"
        EYE = "eye", "چشم"
        DNA = "dna", "تست ژنتیک (DNA)"
        INFECTIOUS = "infectious", "عفونی / تولیدمثل"
        SKIN = "skin", "پوست"
        OTHER = "other", "سایر"

    category = models.CharField("دسته", max_length=12, choices=Category.choices, default=Category.OTHER)
    is_recommended = models.BooleanField("توصیه‌شده قبل از جفت‌گیری", default=False)

    class Meta(LookupBase.Meta):
        verbose_name = "نوع آزمایش سلامت"
        verbose_name_plural = "انواع آزمایش سلامت"


class PersonalityTag(LookupBase):
    """برچسب شخصیت: بازیگوش، آرام، لجباز، بغل‌دوست ..."""

    class Meta(LookupBase.Meta):
        verbose_name = "برچسب شخصیت"
        verbose_name_plural = "برچسب‌های شخصیت"


class Interest(LookupBase):
    """علاقه‌مندی: توپ‌بازی، شنا، طناب‌کشی، دویدن ..."""

    class Meta(LookupBase.Meta):
        verbose_name = "علاقه‌مندی"
        verbose_name_plural = "علاقه‌مندی‌ها"


class Disease(LookupBase):
    """بیماری (فهرست قابل تعریف توسط کاربر). برای هر سگ از این فهرست انتخاب می‌شود."""

    is_hereditary = models.BooleanField("ارثی / ژنتیکی", default=False,
                                        help_text="برای هشدار هنگام جفت‌گیری استفاده می‌شود.")

    class Meta(LookupBase.Meta):
        verbose_name = "بیماری"
        verbose_name_plural = "بیماری‌ها"
