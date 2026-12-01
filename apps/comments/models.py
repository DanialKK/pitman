from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models

from apps.core.models import TimeStampedModel


class Comment(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار بررسی"
        APPROVED = "approved", "تأییدشده"
        REJECTED = "rejected", "ردشده"
        SPAM = "spam", "اسپم"

    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, related_name="+")
    object_id = models.PositiveBigIntegerField()
    target = GenericForeignKey("content_type", "object_id")

    name = models.CharField("نام", max_length=80)
    email = models.EmailField("ایمیل", blank=True)
    phone = models.CharField("تلفن", max_length=20, blank=True)
    body = models.TextField("متن نظر", max_length=2000)

    status = models.CharField("وضعیت", max_length=10, choices=Status.choices, default=Status.PENDING)
    spam_score = models.PositiveSmallIntegerField("امتیاز اسپم", default=0, editable=False)
    spam_reasons = models.CharField("دلیل امتیاز", max_length=300, blank=True, editable=False)
    ip_hash = models.CharField(max_length=64, blank=True, editable=False, db_index=True)

    admin_reply = models.TextField("پاسخ مجموعه", max_length=2000, blank=True)
    replied_at = models.DateTimeField(null=True, blank=True, editable=False)
    approved_at = models.DateTimeField(null=True, blank=True, editable=False)
    moderated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, editable=False,
                                     on_delete=models.SET_NULL, related_name="+")

    class Meta:
        verbose_name = "نظر"
        verbose_name_plural = "نظرها"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["content_type", "object_id", "status"]),
            models.Index(fields=["status", "-created_at"]),
        ]

    def __str__(self):
        return f"{self.name}: {self.body[:40]}"


class BlockedKeyword(TimeStampedModel):
    """کلمه‌ی ممنوع: نظری که این کلمه را داشته باشد امتیاز اسپم می‌گیرد. توسط مدیر در پنل مدیریت می‌شود."""

    word = models.CharField("کلمه یا عبارت", max_length=100, unique=True)
    is_active = models.BooleanField("فعال", default=True)

    class Meta:
        verbose_name = "کلمهٔ ممنوع"
        verbose_name_plural = "کلمات ممنوع"
        ordering = ["word"]

    def __str__(self):
        return self.word
