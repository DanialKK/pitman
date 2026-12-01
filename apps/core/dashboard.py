"""
رجیستری داشبورد.

۱) ویجت‌ها: هر اپ یک تابع provider ثبت می‌کند که (request) را می‌گیرد و dict یا لیستی از dict برمی‌گرداند:

    {"key": "...", "size": "stat" | "box" | "full", "order": 10,
     "template": "app/widgets/x.html", "context": {...}}

   size:
     stat — کارت آمار کوچک (همه هم‌اندازه، در یک ردیف)
     box  — جعبهٔ نیم‌عرض با ارتفاع ثابت (محتوا داخلش اسکرول می‌شود)
     full — جعبهٔ تمام‌عرض با ارتفاع ثابت
   برای کارت آمار می‌شود از قالب آمادهٔ «core/widgets/stat.html» با
   context = {"label", "value", "url", "hint"} استفاده کرد.

۲) دکمه‌های میان‌بُر بالای داشبورد: register_quick_action("ثبت سگ", "pedigree:dog_create", min_role="editor")
"""
from collections.abc import Callable
from dataclasses import dataclass

_PROVIDERS: list[Callable] = []


def register_dashboard_provider(func: Callable) -> Callable:
    if func not in _PROVIDERS:
        _PROVIDERS.append(func)
    return func


def collect_widgets(request) -> list[dict]:
    widgets = []
    for provider in _PROVIDERS:
        data = provider(request)
        if data:
            widgets.extend(data if isinstance(data, list) else [data])
    return sorted(widgets, key=lambda w: w.get("order", 100))


def group_widgets(widgets: list[dict]) -> dict[str, list[dict]]:
    groups = {"stat": [], "box": []}
    for w in widgets:
        size = w.get("size", "box")
        groups["stat" if size == "stat" else "box"].append({**w, "size": size})
    return groups


@dataclass(frozen=True)
class QuickAction:
    label: str
    url_name: str
    min_role: str = "editor"
    order: int = 100


_ACTIONS: list[QuickAction] = []


def register_quick_action(label: str, url_name: str, min_role: str = "editor", order: int = 100) -> None:
    if all(a.url_name != url_name for a in _ACTIONS):
        _ACTIONS.append(QuickAction(label, url_name, min_role, order))


def get_quick_actions(user) -> list[QuickAction]:
    from apps.accounts.models import Role

    return sorted(
        (a for a in _ACTIONS if Role.at_least(user.role, a.min_role)),
        key=lambda a: (a.order, a.label),
    )
