import logging
import os
import uuid
from urllib.parse import urlparse

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models import Q

from apps.core.models import TimeStampedModel
from apps.filestore.services import get_active_config, storage_for
from apps.filestore.storage import get_media_storage
from apps.filestore.validation import RASTER_IMAGE_EXT as IMAGE_EXT  # dog photos need raster (og:image, previews): no SVG

logger = logging.getLogger(__name__)

VIDEO_EXT = (".mp4", ".webm", ".mov", ".m4v")
VIDEO_HOSTS = ("youtube.com", "youtu.be", "aparat.com", "vimeo.com")


def guess_kind(name_or_url: str) -> str:
    """photo / video از روی پسوند یا دامنهٔ لینک."""
    parsed = urlparse(name_or_url)
    path = (parsed.path or name_or_url).lower()
    host = (parsed.hostname or "").lower()
    if path.endswith(VIDEO_EXT) or any(host == h or host.endswith("." + h) for h in VIDEO_HOSTS):
        return "video"
    return "photo"


def media_upload_to(instance, filename):
    # نام تصادفی: قابل حدس‌زدن نیست و برخوردی ندارد
    ext = os.path.splitext(filename)[1].lower()
    return f"dogs/{instance.dog_id}/{uuid.uuid4().hex}{ext}"


class DogMedia(TimeStampedModel):
    """
    عکس و فیلم سگ — یا فایل آپلودی (`file`) یا لینک (`url`).

    فایل آپلودی روی سرور S3 «فعال» ذخیره می‌شود؛ اگر هیچ سروری فعال نباشد روی سرور اصلی
    (MEDIA_ROOT، مخصوص توسعه). `storage_config` یادآوری می‌کند فایل روی کدام backend است
    تا با تغییر سرور فعال، لینک فایل‌های قبلی خراب نشود.
    """

    class Kind(models.TextChoices):
        PHOTO = "photo", "عکس"
        VIDEO = "video", "فیلم"

    dog = models.ForeignKey("pedigree.Dog", on_delete=models.CASCADE, related_name="media")
    kind = models.CharField("نوع", max_length=5, choices=Kind.choices, default=Kind.PHOTO)
    file = models.FileField("فایل آپلودی", upload_to=media_upload_to, storage=get_media_storage,
                            blank=True, max_length=300)
    storage_config = models.ForeignKey(
        "filestore.StorageConfig", null=True, blank=True, editable=False,
        on_delete=models.PROTECT, related_name="media",
    )
    url = models.URLField("یا لینک فایل", max_length=1000, blank=True,
                          help_text="اگر فایل را قبلاً جای دیگری آپلود کرده‌اید، لینکش را بگذارید.")
    thumbnail_url = models.URLField("لینک تصویر بندانگشتی", max_length=1000, blank=True)
    caption = models.CharField("توضیح", max_length=200, blank=True)
    taken_on = models.DateField("تاریخ", null=True, blank=True)
    is_cover = models.BooleanField("عکس اصلی", default=False)
    sort_order = models.PositiveSmallIntegerField("ترتیب", default=0)

    class Meta:
        verbose_name = "رسانه"
        verbose_name_plural = "رسانه‌ها"
        ordering = ["sort_order", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["dog"], condition=Q(is_cover=True), name="uniq_cover_per_dog"),
        ]

    def __str__(self):
        return self.caption or self.file.name or self.url

    # ---------------------------------------------------------------- نمایش
    @property
    def display_url(self) -> str:
        if self.file:
            return storage_for(self.storage_config).url(self.file.name)
        return self.url

    @property
    def is_uploaded(self) -> bool:
        return bool(self.file)

    @property
    def preview_url(self):
        return self.thumbnail_url or (self.display_url if self.kind == self.Kind.PHOTO else "")

    @property
    def is_direct_video(self):
        if self.kind != self.Kind.VIDEO:
            return False
        name = self.file.name if self.file else urlparse(self.url).path
        return name.lower().endswith(VIDEO_EXT)

    # ---------------------------------------------------------------- اعتبارسنجی
    def clean(self):
        if bool(self.file) == bool(self.url):
            raise ValidationError("یکی از «فایل آپلودی» یا «لینک» را (فقط یکی) پر کنید.")

        if self.url and settings.MEDIA_ALLOWED_HOSTS:
            host = urlparse(self.url).hostname or ""
            if not any(host == h or host.endswith("." + h) for h in settings.MEDIA_ALLOWED_HOSTS):
                raise ValidationError({"url": "این دامنه برای ذخیرهٔ رسانه مجاز نیست."})

        if self.file and not self.file._committed:  # آپلود جدید
            ext = os.path.splitext(self.file.name)[1].lower()
            allowed = VIDEO_EXT + IMAGE_EXT
            if ext not in allowed:
                raise ValidationError({"file": f"پسوند فایل مجاز نیست. مجاز: {' '.join(allowed)}"})
            expected = "video" if ext in VIDEO_EXT else "photo"
            if self.kind != expected:
                raise ValidationError({"kind": f"این فایل از نوع «{'فیلم' if expected == 'video' else 'عکس'}» است."})
            limit_mb = settings.MEDIA_MAX_VIDEO_MB if expected == "video" else settings.MEDIA_MAX_IMAGE_MB
            if self.file.size > limit_mb * 1024 * 1024:
                raise ValidationError({"file": f"حجم فایل بیشتر از {limit_mb} مگابایت است."})

        if self.is_cover and self.kind != self.Kind.PHOTO:
            raise ValidationError({"is_cover": "فقط عکس می‌تواند عکس اصلی باشد."})

    # ---------------------------------------------------------------- ذخیره
    def save(self, *args, **kwargs):
        old_name = old_config = None
        new_upload = bool(self.file) and not self.file._committed
        if new_upload:
            self.storage_config = get_active_config()  # همان backend که FileField استفاده می‌کند
            if self.pk:
                old = type(self).objects.filter(pk=self.pk).select_related("storage_config").first()
                if old and old.file:
                    old_name, old_config = old.file.name, old.storage_config
        with transaction.atomic():
            if self.is_cover:
                type(self).objects.filter(dog_id=self.dog_id, is_cover=True).exclude(pk=self.pk).update(is_cover=False)
            super().save(*args, **kwargs)
        if old_name:
            self._delete_stored(old_name, old_config)

    def delete_stored_file(self):
        if self.file:
            self._delete_stored(self.file.name, self.storage_config)

    @staticmethod
    def _delete_stored(name, config):
        try:
            storage_for(config).delete(name)
        except Exception:  # noqa: BLE001 — حذف فایل نباید جلوی حذف رکورد را بگیرد
            logger.exception("حذف فایل %s از backend ناموفق بود", name)
