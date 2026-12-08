import os
import uuid
from datetime import date

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.core.models import TimeStampedModel
from apps.filestore.mixins import StoredFileMixin
from apps.filestore.storage import get_media_storage
from apps.filestore.validation import IMAGE_EXT, SVG_MAX_BYTES, SVG_MIME, looks_like_svg, read_all, validate_svg

VIDEO_EXT = (".mp4", ".webm", ".mov", ".m4v")


def blog_media_upload_to(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f"blog/{date.today():%Y/%m}/{uuid.uuid4().hex}{ext}"


def sniff_media(head: bytes) -> tuple[str, str] | None:
    """نوع واقعی فایل از روی بایت‌های ابتدایی: (kind, mime) یا None."""
    if head.startswith(b"\xff\xd8\xff"):
        return "image", "image/jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image", "image/png"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return "image", "image/gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image", "image/webp"
    if head[4:8] == b"ftyp":
        brand = head[8:12]
        if brand in (b"avif", b"avis"):
            return "image", "image/avif"
        return "video", "video/mp4" if brand != b"qt  " else "video/quicktime"
    if head.startswith(b"\x1a\x45\xdf\xa3"):
        return "video", "video/webm"
    if looks_like_svg(head):
        return "image", SVG_MIME
    return None


class Media(StoredFileMixin, TimeStampedModel):
    """
    کتابخانهٔ رسانه (مثل وردپرس): عکس و فیلم آپلودی (روی S3 فعال یا سرور اصلی) یا لینک مستقیم.
    نوشته‌ها فقط شناسهٔ رسانه را نگه می‌دارند و آدرس هنگام نمایش ساخته می‌شود.
    """

    STORED_FIELD = "file"

    class Kind(models.TextChoices):
        IMAGE = "image", "عکس"
        VIDEO = "video", "فیلم"

    kind = models.CharField("نوع", max_length=5, choices=Kind.choices, default=Kind.IMAGE)
    file = models.FileField("فایل", upload_to=blog_media_upload_to, storage=get_media_storage, blank=True, max_length=300)
    external_url = models.URLField("یا لینک مستقیم", max_length=1000, blank=True,
                                   help_text="لینک مستقیم به فایل عکس یا فیلم (مثلاً روی S3).")
    title = models.CharField("عنوان", max_length=200, blank=True)
    alt_text = models.CharField("متن جایگزین (alt)", max_length=255, blank=True,
                                help_text="برای دسترس‌پذیری و سئوی عکس؛ توضیح کوتاه تصویر.")
    caption = models.CharField("زیرنویس پیش‌فرض", max_length=300, blank=True)
    original_name = models.CharField("نام فایل اصلی", max_length=255, blank=True, editable=False)
    mime_type = models.CharField("نوع MIME", max_length=100, blank=True, editable=False)
    size_bytes = models.BigIntegerField("حجم (بایت)", default=0, editable=False)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="آپلودکننده", null=True, blank=True,
                                    editable=False, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        verbose_name = "رسانه"
        verbose_name_plural = "رسانه‌ها"
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["kind", "-created_at"])]

    def __str__(self):
        return self.title or self.original_name or f"رسانه #{self.pk}"

    @property
    def display_url(self) -> str:
        return self.stored_url or self.external_url

    @property
    def is_uploaded(self) -> bool:
        return bool(self.file)

    @property
    def is_image(self) -> bool:
        return self.kind == self.Kind.IMAGE

    # ---------------------------------------------------------------- اعتبارسنجی
    def clean(self):
        if bool(self.file) == bool(self.external_url):
            raise ValidationError("یا فایل آپلود کنید یا لینک مستقیم بدهید (فقط یکی).")
        if self.external_url:
            ext = os.path.splitext(self.external_url.split("?")[0])[1].lower()
            if ext in IMAGE_EXT:
                self.kind = self.Kind.IMAGE
            elif ext in VIDEO_EXT:
                self.kind = self.Kind.VIDEO
            else:
                raise ValidationError({"external_url": "لینک باید مستقیماً به فایل عکس یا فیلم اشاره کند."})
        elif not self.file._committed:
            self._validate_upload()

    def _validate_upload(self):
        f = self.file
        ext = os.path.splitext(f.name)[1].lower()
        if ext not in IMAGE_EXT + VIDEO_EXT:
            raise ValidationError({"file": f"پسوند فایل مجاز نیست. مجاز: {' '.join(IMAGE_EXT + VIDEO_EXT)}"})
        pos = f.tell() if hasattr(f, "tell") else 0
        f.seek(0)
        head = f.read(32)
        f.seek(pos if pos else 0)
        sniffed = sniff_media(head)
        expected = "image" if ext in IMAGE_EXT else "video"
        if sniffed is None or sniffed[0] != expected:
            raise ValidationError({"file": "محتوای فایل با پسوندش جور نیست (فایل معتبر عکس/فیلم نیست)."})
        if sniffed[1] == SVG_MIME:
            validate_svg(read_all(f))  # never stored unless it is plain graphics
        self.kind, self.mime_type = sniffed
        limit_mb = settings.MEDIA_MAX_VIDEO_MB if self.kind == "video" else settings.MEDIA_MAX_IMAGE_MB
        if f.size > limit_mb * 1024 * 1024:
            raise ValidationError({"file": f"حجم فایل بیشتر از {limit_mb} مگابایت است."})

    def save(self, *args, **kwargs):
        if self.file and not self.file._committed:
            self.original_name = self.original_name or os.path.basename(self.file.name)[:255]
            self.size_bytes = self.file.size
            if not self.mime_type:
                head = self.file.read(32)
                self.file.seek(0)
                sniffed = sniff_media(head)
                if sniffed:
                    self.kind, self.mime_type = sniffed
        if not self.title:
            self.title = os.path.splitext(self.original_name)[0][:200] if self.original_name else ""
        super().save(*args, **kwargs)

    def used_in_settings(self) -> bool:
        """آیا در عکس هدر، عکس «معرفی ما»، لوگو، عکس عنوان یا متن قوانین «تنظیمات مجموعه» استفاده شده است؟"""
        from apps.core.models import KennelSettings

        ks = KennelSettings.objects.filter(pk=1).first()
        if not ks:
            return False
        if self.pk in (ks.hero_image_mobile_id, ks.hero_image_desktop_id, ks.about_image_id, ks.logo_image_id,
                       ks.title_graphic_id):
            return True
        return f'data-media-id="{self.pk}"' in (ks.rules_html or "")

    def used_in(self):
        """نوشته‌هایی که این رسانه در متن یا به‌عنوان تصویر شاخص دارند."""
        from .post import Post

        return Post.objects.filter(models.Q(media=self) | models.Q(cover=self)).distinct()
