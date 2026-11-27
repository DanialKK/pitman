from datetime import date, timedelta

from django.db.models import Count, Q

from .models import Dog, Litter, MedicalEvent
from .selectors import media_prefetch


def pedigree_widgets(request):
    today = date.today()
    dogs = Dog.objects.all()
    stats = dogs.aggregate(
        total=Count("id"),
        in_kennel=Count("id", filter=Q(status=Dog.Status.IN_KENNEL)),
        males=Count("id", filter=Q(status=Dog.Status.IN_KENNEL, sex=Dog.Sex.MALE)),
        females=Count("id", filter=Q(status=Dog.Status.IN_KENNEL, sex=Dog.Sex.FEMALE)),
        ready_breeders=Count("id", filter=Q(status=Dog.Status.IN_KENNEL, role=Dog.Role.BREEDER_READY)),
        puppies_for_sale=Count("id", filter=Q(status=Dog.Status.IN_KENNEL, role=Dog.Role.PUPPY_FOR_SALE)),
    )
    stats["litters"] = Litter.objects.count()
    due = (
        MedicalEvent.objects.filter(next_due__isnull=False, next_due__lte=today + timedelta(days=30))
        .select_related("dog").order_by("next_due")[:8]
    )
    incomplete = (
        Dog.objects.in_kennel().filter(Q(sire__isnull=True) | Q(dam__isnull=True)).order_by("name")[:8]
    )
    recent = Dog.objects.select_related("breed", "variety").prefetch_related(media_prefetch()).order_by("-created_at")[:6]
    return [
        {"key": "pedigree_stats", "order": 10, "template": "pedigree/widgets/stats.html", "context": {"stats": stats}},
        {"key": "pedigree_recent", "order": 20, "template": "pedigree/widgets/recent.html", "context": {"dogs": recent}},
        {"key": "pedigree_due", "order": 30, "template": "pedigree/widgets/due.html", "context": {"events": due, "today": today}},
        {"key": "pedigree_incomplete", "order": 40, "template": "pedigree/widgets/incomplete.html", "context": {"dogs": incomplete}},
    ]
