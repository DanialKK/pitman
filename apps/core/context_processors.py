from apps.accounts.models import Role

from .models import KennelSettings
from .navigation import get_nav_items


def panel(request):
    """اطلاعات مشترک همه‌ی صفحات پنل: مجموعه و منوی کناری."""
    if not request.user.is_authenticated:
        return {}
    items = []
    for item in get_nav_items():
        if not Role.at_least(request.user.role, item.min_role):
            continue
        from django.urls import reverse

        url = reverse(item.url_name)
        prefix = item.match_prefix or url
        items.append(
            {
                "label": item.label,
                "url": url,
                "icon": item.icon,
                "section": item.section,
                "badge": item.badge(request) if item.badge else 0,
                "active": request.path == url
                or (prefix != "/" and request.path.startswith(prefix)),
            }
        )
    return {"kennel": KennelSettings.load(), "nav_items": items}
