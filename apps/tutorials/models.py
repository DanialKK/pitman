import logging
import os
import uuid
from datetime import date

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse

from apps.core.models import TimeStampedModel
from apps.filestore.services import get_active_config, storage_for
from apps.filestore.storage import get_media_storage

from .video import DIRECT_EXT, resolve_video

logger = logging.getLogger(__name__)


def tutorial_upload_to(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f"tutorials/{uuid.uuid4().hex}{ext}"


class Tutorial(TimeStampedModel):
    """
    یک مطلب آموزشی (شبیه وبلاگ): عنوان + توضیح + فیلم.
    فیلم یا آپلودی است (روی S3 فعال، وگرنه سرور اصلی — مثل رسانهٔ سگ‌ها) یا لینک
    (یوتیوب، آپارات، ویمئو یا فایل مستقیم).
    """

    title = models.CharField("عنوان", max_length=200)
    description = models.TextField("توضیح")
    video_file = models.FileField("فیلم (آپلود)", upload_to=tutorial_upload_to, storage=get_media_storage,
                                  blank=True, max_length=300)
    storage_config = models.ForeignKey(
        "filestore.StorageConfig", null=True, blank=True, editable=False,
        on_delete=models.PROTECT, related_name="tutorials",
    )
    video_url = models.URLField("یا لینک فیلم", max_length=1000, blank=True,
                                help_text="یوتیوب، آپارات، ویمئو یا لینک مستقیم mp4/webm.")
    thumbnail_url = models.URLField("لینک تصویر شاخص (اختیاری)", max_length=1000, blank=True)
    is_published = models.BooleanField("منتشرشده", default=True,
                                       help_text="پیش‌نویس‌ها فقط برای ویرایشگرها دیده می‌شوند.")
    published_on = models.DateField("تاریخ انتشار", default=date.today)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="نویسنده", null=True, blank=True, editable=False,
        on_delete=models.SET_NULL, related_name="+",
    )

    class Meta:
        verbose_name = "مطلب آموزشی"
        verbose_name_plural = "آموزش‌ها"
        ordering = ["-published_on", "-id"]
        indexes = [models.Index(fields=["is_published", "-published_on"])]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("tutorials:detail", args=[self.pk])

    # ---------------------------------------------------------------- نمایش
    @property
    def video_source(self) -> str:
        if self.video_file:
            return storage_for(self.storage_config).url(self.video_file.name)
        return self.video_url

    @property
    def player(self) -> dict:
        """{'kind': 'iframe'|'video'|'link', 'src': ...} برای قالب."""
        if self.video_file:
            return {"kind": "video", "src": self.video_source}
        return resolve_video(self.video_url)

    # ---------------------------------------------------------------- اعتبارسنجی
    def clean(self):
        if bool(self.video_file) == bool(self.video_url):
            raise ValidationError("یکی از «فیلم (آپلود)» یا «لینک فیلم» را (فقط یکی) پر کنید.")
        if self.video_file and not self.video_file._committed:
            ext = os.path.splitext(self.video_file.name)[1].lower()
            if ext not in DIRECT_EXT:
                raise ValidationError({"video_file": f"پسوند فیلم مجاز نیست. مجاز: {' '.join(DIRECT_EXT)}"})
            limit = settings.MEDIA_MAX_VIDEO_MB
            if self.video_file.size > limit * 1024 * 1024:
                raise ValidationError({"video_file": f"حجم فیلم بیشتر از {limit} مگابایت است."})

    # ---------------------------------------------------------------- ذخیره
    def save(self, *args, **kwargs):
        old_name = old_config = None
        if self.video_file and not self.video_file._committed:
            self.storage_config = get_active_config()
            if self.pk:
                old = type(self).objects.filter(pk=self.pk).select_related("storage_config").first()
                if old and old.video_file:
                    old_name, old_config = old.video_file.name, old.storage_config
        elif self.video_url and self.pk:
            # از آپلود به لینک عوض شده: فایل قبلی را پاک کن
            old = type(self).objects.filter(pk=self.pk).select_related("storage_config").first()
            if old and old.video_file and not self.video_file:
                old_name, old_config = old.video_file.name, old.storage_config
                self.storage_config = None
        super().save(*args, **kwargs)
        if old_name:
            self._delete_stored(old_name, old_config)

    def delete_stored_file(self):
        if self.video_file:
            self._delete_stored(self.video_file.name, self.storage_config)

    @staticmethod
    def _delete_stored(name, config):
        try:
            storage_for(config).delete(name)
        except Exception:  # noqa: BLE001 — حذف فایل نباید جلوی حذف رکورد را بگیرد
            logger.exception("حذف فیلم %s ناموفق بود", name)
