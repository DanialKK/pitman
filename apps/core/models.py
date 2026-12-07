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
    # ---- معرفی ما (بخش صفحهٔ اصلی؛ صفحهٔ جدا ندارد)
    about_title = models.CharField("عنوان «معرفی ما»", max_length=120, default="معرفی ما")
    full_description = models.TextField(
        "متن «معرفی ما» (توضیح کامل)", blank=True,
        help_text="در بخش «معرفی ما» صفحهٔ اصلی نمایش داده می‌شود (خط‌ها حفظ می‌شوند).",
    )
    about_image = models.ForeignKey(
        "blog.Media", verbose_name="عکس زمینهٔ «معرفی ما»", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
        help_text="الزامی. این عکس به‌صورت تکرارشونده (کاشی) زمینهٔ کل بخش «معرفی ما» در صفحهٔ اصلی می‌شود و هنگام "
                  "اسکرول آهسته‌تر از صفحه حرکت می‌کند؛ یک لایهٔ تیره هم رویش می‌افتد تا متن خوانا بماند. "
                  "عکس را از کتابخانهٔ رسانه انتخاب یا آپلود کنید. بهتر است یک طرح بی‌درز (seamless) باشد تا لبه‌های "
                  "تکرار دیده نشود؛ مثلاً حدود ۴۰۰×۴۰۰ تا ۸۰۰×۸۰۰، ساده، بدون نوشته و سبک (WebP یا JPG).",
    )
    # قدیمی: جایگزین شده با about_image (مایگریشن 0015 لینک‌های موجود را به رسانه تبدیل کرد). فقط برای سازگاری می‌ماند.
    about_image_url = models.URLField("لینک عکس «معرفی ما» (قدیمی)", max_length=1000, blank=True)

    # ---- تماس با ما (آدرس و تلفن پایین‌تر هست)
    email = models.EmailField("ایمیل", blank=True)
    whatsapp = models.CharField("واتساپ (شماره)", max_length=30, blank=True)
    telegram = models.CharField("تلگرام (آیدی یا لینک)", max_length=120, blank=True)
    instagram = models.CharField("اینستاگرام (آیدی یا لینک)", max_length=120, blank=True)
    working_hours = models.CharField("ساعت کاری", max_length=200, blank=True, help_text="مثلاً شنبه تا چهارشنبه ۹ تا ۱۷")
    map_url = models.URLField(
        "آدرس فریم نقشهٔ گوگل", max_length=1000, blank=True,
        help_text="نقشه‌ای که بالای آدرس متنی در صفحهٔ «تماس با ما» نمایش داده می‌شود. در Google Maps مکان را پیدا کنید ← "
                  "«Share» ← «Embed a map» ← «COPY HTML» و کد کامل را اینجا بچسبانید (فقط آدرس src هم کافی است). "
                  "لینک معمولی اشتراک‌گذاری یا کوتاه‌شده کار نمی‌کند. خالی = بدون نقشه.",
    )
    name_en = models.CharField("نام انگلیسی", max_length=120, default="Pit Man", blank=True)
    phone = models.CharField("تلفن", max_length=30, blank=True)
    address = models.TextField("آدرس", blank=True)
    logo_image = models.ForeignKey(
        "blog.Media", verbose_name="لوگو", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
        help_text="اختیاری. لوگوی کوچک کنار نام مجموعه در هدر سایت (به‌صورت مربع نمایش داده می‌شود). "
                  "عکس مربع و ساده بهتر است؛ از کتابخانهٔ رسانه انتخاب یا آپلود کنید.",
    )
    title_graphic = models.ForeignKey(
        "blog.Media", verbose_name="عکس عنوان انگلیسی", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
        help_text="عکس عنوان انگلیسی به‌صورت فونت گرافی (PNG/WebP/SVG شفاف) که در صفحهٔ اصلی جای نوشتهٔ انگلیسی می‌نشیند؛ خالی = همان نام انگلیسی",
    )
    # قدیمی: جایگزین شده با logo_image (مایگریشن 0015). فقط برای سازگاری می‌ماند.
    logo_url = models.URLField("لینک لوگو (قدیمی)", max_length=1000, blank=True)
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

    # ---- عکس هدر صفحهٔ اصلی (از کتابخانهٔ رسانهٔ وبلاگ)
    hero_image_mobile = models.ForeignKey(
        "blog.Media", verbose_name="عکس هدر برای گوشی", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
        help_text="کل هدر گوشی را می‌پوشاند (لبه‌ها ممکن است کمی بریده شود؛ سوژه را وسط بگذارید). مثلاً ۸۰۰×۵۰۰. اگر خالی باشد، عکس دسکتاپ جایگزین می‌شود.",
    )
    hero_image_desktop = models.ForeignKey(
        "blog.Media", verbose_name="عکس هدر برای صفحهٔ بزرگ", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
        help_text="عکس بدون پس‌زمینه (PNG یا WebP شفاف)؛ سمت چپ هدر، بزرگ و چپ‌چسب می‌نشیند؛ بالایش به خط هدر می‌چسبد و پایینش روی لبهٔ بالای شمارنده‌ها می‌نشیند (بدون رفتن پشت آن‌ها). بدون شمارنده، مماس با خط پایین هدر است. حاشیهٔ شفاف دور عکس را در فایل کم کنید. عکس قدی یا نزدیک به مربع بهتر است.",
    )

    # ---- قوانین (صفحهٔ /rules/)
    rules_title = models.CharField("عنوان صفحهٔ قوانین", max_length=120, blank=True, default="قوانین")
    rules_html = models.TextField(
        "متن قوانین", blank=True,
        help_text="با ویرایشگر کامل (عکس، جدول، فیلم). فقط HTML امن ذخیره می‌شود.",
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

    @property
    def hero_mobile_url(self) -> str:
        return self.hero_image_mobile.display_url if self.hero_image_mobile_id else ""

    @property
    def hero_desktop_url(self) -> str:
        return self.hero_image_desktop.display_url if self.hero_image_desktop_id else ""

    @property
    def map_embed_url(self) -> str:
        """آدرس امنِ iframe نقشه یا رشتهٔ خالی (لینک‌های قدیمیِ غیر embed نمایش داده نمی‌شوند)."""
        from apps.core.maps import extract_map_embed_url

        return extract_map_embed_url(self.map_url)

    @property
    def about_image_src(self) -> str:
        """آدرس عکس زمینهٔ «معرفی ما»: از کتابخانهٔ رسانه، وگرنه لینک قدیمی."""
        return self.about_image.display_url if self.about_image_id else self.about_image_url

    @property
    def title_graphic_src(self) -> str:
        """آدرس عکس عنوان انگلیسی؛ خالی = نوشتهٔ name_en نمایش داده می‌شود."""
        return self.title_graphic.display_url if self.title_graphic_id else ""

    @property
    def logo_src(self) -> str:
        """آدرس لوگو: از کتابخانهٔ رسانه، وگرنه لینک قدیمی."""
        return self.logo_image.display_url if self.logo_image_id else self.logo_url

    @property
    def rules_rendered(self) -> str:
        """HTML امنِ قوانین با آدرس به‌روز رسانه‌ها (همان رندر وبلاگ)."""
        from apps.blog.render import render_html

        return render_html(self.rules_html)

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
    button_label = models.CharField(
        "نوشتهٔ دکمه", max_length=60, blank=True,
        help_text="اختیاری؛ همراه با «آدرس دکمه» پر شود (هر دو یا هیچ‌کدام).",
    )
    button_url = models.CharField(
        "آدرس دکمه", max_length=500, blank=True,
        help_text="با / شروع شود (مثلاً /contact/) یا با https://",
    )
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
        label, url = (self.button_label or "").strip(), (self.button_url or "").strip()
        if bool(label) != bool(url):
            raise ValidationError({"button_label" if not label else "button_url":
                                   "نوشتهٔ دکمه و آدرس دکمه را هر دو پر کنید یا هر دو را خالی بگذارید."})
        if url and not (url.startswith("https://") or (url.startswith("/") and not url.startswith(("//", "/\\")))):
            raise ValidationError({"button_url": "آدرس باید با / (مثلاً /contact/) یا با https:// شروع شود."})


def sponsor_upload_to(instance, filename):
    return f"sponsors/{uuid.uuid4().hex}{os.path.splitext(filename)[1].lower()}"


class Sponsor(StoredFileMixin, TimeStampedModel):
    """لوگوی اسپانسر در نوار لوگوهای صفحهٔ اصلی (بدون لینک؛ متن فقط هنگام هاور دیده می‌شود)."""

    STORED_FIELD = "image"

    image = models.FileField("لوگو", upload_to=sponsor_upload_to, storage=get_media_storage, max_length=300)
    hover_text = models.CharField("متن هنگام هاور", max_length=120, blank=True)
    sort_order = models.PositiveSmallIntegerField("ترتیب نمایش", default=0, help_text="عدد کمتر، زودتر.")
    is_active = models.BooleanField("نمایش داده شود", default=True)

    class Meta:
        verbose_name = "لوگوی اسپانسر"
        verbose_name_plural = "لوگوهای اسپانسرها"
        ordering = ["sort_order", "id"]

    def __str__(self):
        return self.hover_text or f"لوگو {self.pk}"

    @property
    def display_image(self) -> str:
        return self.stored_url

    def clean(self):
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
