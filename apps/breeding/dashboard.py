from datetime import date

from django.urls import reverse

from .models import Mating


def breeding_widgets(request):
    today = date.today()
    open_matings = list(
        Mating.objects.filter(status__in=Mating.OPEN_STATUSES).select_related("sire", "dam").order_by("mated_on")
    )
    for m in open_matings:
        m.days_left = (m.expected_due - today).days
    open_matings.sort(key=lambda m: m.days_left)
    return [
        {"key": "b_open_stat", "size": "stat", "order": 4, "template": "core/widgets/stat.html",
         "context": {"label": "جفت‌گیری در انتظار نتیجه", "value": len(open_matings),
                     "url": reverse("breeding:mating_list") + "?status=pending"}},
        {"key": "b_open", "size": "box", "order": 10, "template": "breeding/widgets/open.html",
         "context": {"matings": open_matings[:15]}},
    ]
