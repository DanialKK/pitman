from django.urls import reverse

from .services import pending_count


def comments_widgets(request):
    from apps.accounts.models import Role

    if not Role.at_least(request.user.role, Role.EDITOR):
        return []
    return [{
        "key": "cm_pending", "size": "stat", "order": 7, "template": "core/widgets/stat.html",
        "context": {"label": "نظر در انتظار بررسی", "value": pending_count(),
                    "url": reverse("comments:list") + "?status=pending"},
    }]
