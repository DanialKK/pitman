from datetime import date

from .models import Mating


def breeding_widgets(request):
    today = date.today()
    open_matings = list(
        Mating.objects.filter(status__in=Mating.OPEN_STATUSES).select_related("sire", "dam").order_by("mated_on")[:8]
    )
    for m in open_matings:
        m.days_left = (m.expected_due - today).days
    return {
        "key": "breeding_open", "order": 25, "template": "breeding/widgets/open.html",
        "context": {"matings": open_matings},
    }
