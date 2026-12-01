"""
رجیستری منوی کناری.

هر اپ در ready() خودش آیتم‌های منو را ثبت می‌کند تا اپ‌های جدید بدون دست‌زدن
به قالب‌ها در پنل ظاهر شوند:

    from apps.core.navigation import NavItem, register_nav
    register_nav(NavItem("سگ‌ها", "pedigree:dog_list", icon="paw", order=10))
"""
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class NavItem:
    label: str
    url_name: str
    icon: str = "dot"
    order: int = 100
    min_role: str = "viewer"
    section: str = ""
    match_prefix: str = ""  # اگر مسیر با این پیشوند شروع شد آیتم فعال شود
    badge: Callable | None = None  # badge(request) -> int ؛ عدد کنار منو (مثلاً پیام‌های خوانده‌نشده)


_REGISTRY: list[NavItem] = []


def register_nav(item: NavItem) -> None:
    if all(i.url_name != item.url_name for i in _REGISTRY):
        _REGISTRY.append(item)


def get_nav_items() -> list[NavItem]:
    return sorted(_REGISTRY, key=lambda i: (i.order, i.label))
