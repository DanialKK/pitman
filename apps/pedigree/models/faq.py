from django.db import models

from apps.core.models import FAQItem


class VarietyFAQ(FAQItem):
    """سؤال‌های پرتکرار یک زیررده (مثلاً «بولی» یا «اروپایی» دوبرمن)."""

    variety = models.ForeignKey("pedigree.Variety", on_delete=models.CASCADE, related_name="faqs",
                                verbose_name="زیررده")

    class Meta:
        verbose_name = "سؤال زیررده"
        verbose_name_plural = "سؤال‌های زیررده"
        ordering = ["sort_order", "id"]
