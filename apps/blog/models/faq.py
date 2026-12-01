from django.db import models

from apps.core.models import FAQItem


class PostFAQ(FAQItem):
    """سؤال‌های پرتکرار همان نوشته (مستقل از زیررده‌ها و صفحهٔ اصلی)."""

    post = models.ForeignKey("blog.Post", on_delete=models.CASCADE, related_name="faqs", verbose_name="نوشته")

    class Meta:
        verbose_name = "سؤال نوشته"
        verbose_name_plural = "سؤال‌های نوشته"
        ordering = ["sort_order", "id"]
