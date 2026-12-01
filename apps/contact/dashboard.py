from django.urls import reverse

from .models import ContactMessage


def contact_widgets(request):
    from apps.accounts.models import Role

    if not Role.at_least(request.user.role, Role.EDITOR):
        return []
    unread = ContactMessage.objects.filter(is_read=False).count()
    latest = list(ContactMessage.objects.select_related("dog")[:10])
    return [
        {"key": "contact_unread", "size": "stat", "order": 6, "template": "core/widgets/stat.html",
         "context": {"label": "پیام خوانده‌نشده", "value": unread,
                     "url": reverse("contact:message_list") + "?status=unread"}},
        {"key": "contact_latest", "size": "box", "order": 40, "template": "contact/widgets/latest.html",
         "context": {"messages_list": latest}},
    ]
