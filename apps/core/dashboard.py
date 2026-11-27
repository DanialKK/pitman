"""
رجیستری ویجت‌های داشبورد.

هر اپ یک تابع provider ثبت می‌کند که (request) را می‌گیرد و dict برمی‌گرداند:
    {"key": "...", "template": "app/_widget.html", "context": {...}, "order": 10}
"""
from collections.abc import Callable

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
