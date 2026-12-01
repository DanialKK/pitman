"""منطق پیام‌ها (قابل استفاده در فرم عمومی سایت و API بعدی)."""
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import ContactMessage


def unread_count() -> int:
    return ContactMessage.objects.filter(is_read=False).count()


def create_message(*, name, message, phone="", email="", subject="", source=ContactMessage.Source.CONTACT_PAGE, dog=None):
    """پیام جدید می‌سازد (اعتبارسنجی کامل)؛ در خطا ValidationError."""
    if dog is not None and not (dog.for_sale and dog.contact_button_enabled):
        # دکمهٔ تماس فقط برای سگ‌هایی که از پنل فعال شده‌اند کار می‌کند
        raise ValidationError("دکمهٔ تماس این سگ فعال نیست.")
    obj = ContactMessage(
        name=(name or "").strip(), phone=(phone or "").strip(), email=(email or "").strip(),
        subject=(subject or "").strip(), message=(message or "").strip(), source=source, dog=dog,
    )
    obj.full_clean()
    obj.save()
    return obj


def mark(message: ContactMessage, action: str, user=None) -> None:
    """action: read | unread | handled | reopen"""
    if action == "read":
        message.is_read = True
    elif action == "unread":
        message.is_read = False
        message.is_handled = False
        message.handled_at = message.handled_by = None
    elif action == "handled":
        message.is_read = True
        message.is_handled = True
        message.handled_at = timezone.now()
        message.handled_by = user
    elif action == "reopen":
        message.is_handled = False
        message.handled_at = message.handled_by = None
    else:
        raise ValueError(action)
    message.save()
