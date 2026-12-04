import os
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models

from apps.filestore.mixins import StoredFileMixin
from apps.filestore.storage import get_media_storage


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
    short_description = models.CharField(
        "توضیح کوتاه", max_length=300, blank=True,
        help_text="یک یا دو جمله؛ بالای صفحهٔ اصلی و در توضیحات صفحه (meta) نمایش داده می‌شود.",
    )
    # ---- دربارهٔ ما
    about_title = models.CharField("عنوان «دربارهٔ ما»", max_length=120, default="دربارهٔ ما")
    full_description = models.TextField(
        "متن دربارهٔ ما (توضیح کامل)", blank=True,
        help_text="در بخش «دربارهٔ ما» سایت نمایش داده می‌شود (خط‌ها حفظ می‌شوند).",
    )
    about_image_url = models.URLField("لینک عکس «دربارهٔ ما» (اختیاری)", max_length=1000, blank=True)

    # ---- تماس با ما (آدرس و تلفن پایین‌تر هست)
    email = models.EmailField("ایمیل", blank=True)
    whatsapp = models.CharField("واتساپ (شماره)", max_length=30, blank=True)
    telegram = models.CharField("تلگرام (آیدی یا لینک)", max_length=120, blank=True)
    instagram = models.CharField("اینستاگرام (آیدی یا لینک)", max_length=120, blank=True)
    working_hours = models.CharField("ساعت کاری", max_length=200, blank=True, help_text="مثلاً شنبه تا چهارشنبه ۹ تا ۱۷")
    map_url = models.URLField("لینک نقشه", max_length=1000, blank=True)
    name_en = models.CharField("نام انگلیسی", max_length=120, default="Pit Man", blank=True)
    phone = models.CharField("تلفن", max_length=30, blank=True)
    address = models.TextField("آدرس", blank=True)
    logo_url = models.URLField("لینک لوگو", max_length=1000, blank=True)
    default_generations = models.PositiveSmallIntegerField(
        "تعداد نسل پیش‌فرض شجره", default=4
    )
    qr_label = models.CharField(
        "نوشتهٔ وسط QR (انگلیسی)", max_length=12, blank=True, default="PITMAN",
        validators=[RegexValidator(
            r"^[A-Za-z0-9 .&-]*$", "فقط حرف انگلیسی، عدد، فاصله و - . & مجاز است.")],
        help_text="نام لاتین کوتاه مجموعه که وسط QR هر سگ چاپ می‌شود، مثلاً PITMAN یا PETCITY. "
                  "هرچه کوتاه‌تر، اسکن در اندازهٔ کوچک راحت‌تر. خالی = بدون نوشته (راحت‌ترین اسکن).",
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


IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif")


def card_upload_to(instance, filename):
    return f"home/{uuid.uuid4().hex}{os.path.splitext(filename)[1].lower()}"


class HomeCard(StoredFileMixin, TimeStampedModel):
    """کارت صفحهٔ اصلی (مثلاً «داگ واکر»، «مشاوره»): عکس + عنوان + متن."""

    STORED_FIELD = "image"

    title = models.CharField("عنوان", max_length=120)
    text = models.TextField("متن")
    image = models.FileField("عکس (آپلود)", upload_to=card_upload_to, storage=get_media_storage,
                             blank=True, max_length=300)
    image_url = models.URLField("یا لینک عکس", max_length=1000, blank=True)
    sort_order = models.PositiveSmallIntegerField("ترتیب نمایش", default=0, help_text="عدد کمتر، زودتر.")
    is_active = models.BooleanField("نمایش داده شود", default=True)

    class Meta:
        verbose_name = "کارت صفحهٔ اصلی"
        verbose_name_plural = "کارت‌های صفحهٔ اصلی"
        ordering = ["sort_order", "id"]

    def __str__(self):
        return self.title

    @property
    def display_image(self) -> str:
        return self.stored_url or self.image_url

    def clean(self):
        if self.image and self.image_url:
            raise ValidationError("یا عکس آپلود کنید یا لینک بدهید (نه هر دو).")
        if self.image and not self.image._committed:
            ext = os.path.splitext(self.image.name)[1].lower()
            if ext not in IMAGE_EXT:
                raise ValidationError({"image": f"پسوند عکس مجاز نیست. مجاز: {' '.join(IMAGE_EXT)}"})
            limit = settings.MEDIA_MAX_IMAGE_MB
            if self.image.size > limit * 1024 * 1024:
                raise ValidationError({"image": f"حجم عکس بیشتر از {limit} مگابایت است."})


class HomeCounter(TimeStampedModel):
    """شمارنده‌ی صفحهٔ اصلی: عنوان + عدد (مثلاً «سگ‌ها» ۱۲۰+، «رضایتمندی» ۹۸٪)."""

    title = models.CharField("عنوان", max_length=80)
    number = models.PositiveIntegerField("عدد")
    suffix = models.CharField("پسوند (اختیاری)", max_length=10, blank=True, help_text="مثلاً + یا ٪")
    sort_order = models.PositiveSmallIntegerField("ترتیب نمایش", default=0, help_text="عدد کمتر، زودتر.")
    is_active = models.BooleanField("نمایش داده شود", default=True)

    class Meta:
        verbose_name = "شمارنده‌ی صفحهٔ اصلی"
        verbose_name_plural = "شمارنده‌های صفحهٔ اصلی"
        ordering = ["sort_order", "id"]

    def __str__(self):
        return f"{self.title}: {self.number}{self.suffix}"


class FAQItem(TimeStampedModel):
    """پایهٔ «سوال و جواب» (مستقل برای هر مالک: زیررده، صفحهٔ اصلی، نوشتهٔ وبلاگ)."""

    question = models.CharField("سوال", max_length=300)
    answer = models.TextField("پاسخ", max_length=3000,
                              help_text="متن ساده؛ خط‌ها حفظ می‌شوند. HTML نوشته نشود.")
    sort_order = models.PositiveSmallIntegerField("ترتیب نمایش", default=0, help_text="عدد کمتر، زودتر.")
    is_active = models.BooleanField("نمایش داده شود", default=True)

    class Meta:
        abstract = True
        ordering = ["sort_order", "id"]

    def __str__(self):
        return self.question


class HomeFAQ(FAQItem):
    class Meta:
        verbose_name = "سؤال صفحهٔ اصلی"
        verbose_name_plural = "سؤال‌های صفحهٔ اصلی"
        ordering = ["sort_order", "id"]
