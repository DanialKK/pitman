from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse

from apps.core.models import TimeStampedModel


class ContactMessage(TimeStampedModel):
    """
    پیام «تماس با ما» یا درخواست از «دکمهٔ تماس» یک سگ (توله / مولد قابل فروش).
    فرم عمومی سایت بعداً با contact.services.create_message پیام را اینجا می‌سازد؛
    پنل فقط مدیریتش می‌کند.
    """

    class Source(models.TextChoices):
        CONTACT_PAGE = "contact", "فرم تماس با ما"
        DOG_BUTTON = "dog", "دکمهٔ تماس سگ"
        OTHER = "other", "سایر"

    name = models.CharField("نام", max_length=120)
    phone = models.CharField("تلفن", max_length=30, blank=True)
    email = models.EmailField("ایمیل", blank=True)
    subject = models.CharField("موضوع", max_length=150, blank=True)
    message = models.TextField("پیام")
    source = models.CharField("منبع", max_length=8, choices=Source.choices, default=Source.CONTACT_PAGE)
    dog = models.ForeignKey(
        "pedigree.Dog", verbose_name="سگ مربوط", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="contact_messages",
    )

    is_read = models.BooleanField("خوانده‌شده", default=False)
    is_handled = models.BooleanField("پیگیری‌شده", default=False)
    handled_at = models.DateTimeField("زمان پیگیری", null=True, blank=True, editable=False)
    handled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="پیگیری‌کننده", null=True, blank=True, editable=False,
        on_delete=models.SET_NULL, related_name="+",
    )
    internal_note = models.TextField("یادداشت داخلی", blank=True)

    class Meta:
        verbose_name = "پیام"
        verbose_name_plural = "پیام‌ها"
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["is_read", "-created_at"]), models.Index(fields=["is_handled"])]

    def __str__(self):
        return f"{self.name}: {self.subject or self.message[:30]}"

    def get_absolute_url(self):
        return reverse("contact:message_detail", args=[self.pk])

    def clean(self):
        if not self.phone and not self.email:
            raise ValidationError("حداقل یکی از «تلفن» یا «ایمیل» لازم است.")
