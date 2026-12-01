"""
مدل قدیمی «آموزش» — فقط برای مایگریشن و انتقال به وبلاگ (apps.blog). منطق/نمایش حذف شده است.
فیلدها عمداً بدون تغییر مانده‌اند تا مایگریشن‌های قبلی معتبر بمانند.
"""
import os
import uuid
from datetime import date

from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel
from apps.filestore.storage import get_media_storage


def tutorial_upload_to(instance, filename):  # مرجعِ مایگریشن 0001
    ext = os.path.splitext(filename)[1].lower()
    return f"tutorials/{uuid.uuid4().hex}{ext}"


class Tutorial(TimeStampedModel):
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
        verbose_name = "مطلب آموزشی (قدیمی)"
        verbose_name_plural = "آموزش‌ها (قدیمی)"
        ordering = ["-published_on", "-id"]
        indexes = [models.Index(fields=["is_published", "-published_on"])]

    def __str__(self):
        return self.title
