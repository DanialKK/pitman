from datetime import date, timedelta

from django.db.models import Count, Q
from django.urls import reverse

from .models import Dog, Litter, MedicalEvent
from .selectors import media_prefetch


def _stat(key, order, label, value, url, hint=""):
    return {"key": key, "size": "stat", "order": order, "template": "core/widgets/stat.html",
            "context": {"label": label, "value": value, "url": url, "hint": hint}}


def pedigree_widgets(request):
    today = date.today()
    counts = Dog.objects.aggregate(
        n_in_kennel=Count("id", filter=Q(status=Dog.Status.IN_KENNEL)),
        n_ready=Count("id", filter=Q(status=Dog.Status.IN_KENNEL, role=Dog.Role.BREEDER_READY)),
        n_for_sale=Count("id", filter=Q(status=Dog.Status.IN_KENNEL, for_sale=True)),
        n_contact_on=Count("id", filter=Q(status=Dog.Status.IN_KENNEL, for_sale=True, contact_button_enabled=True)),
    )
    dog_list = reverse("pedigree:dog_list")
    due = list(
        MedicalEvent.objects.filter(next_due__isnull=False, next_due__lte=today + timedelta(days=30))
        .select_related("dog").order_by("next_due")[:15]
    )
    for_sale = list(
        Dog.objects.for_sale().select_related("breed", "variety").prefetch_related(media_prefetch()).order_by("name")[:15]
    )
    recent_dogs = list(
        Dog.objects.select_related("breed", "variety").prefetch_related(media_prefetch()).order_by("-created_at")[:15]
    )
    recent_litters = list(Litter.objects.select_related("sire", "dam").order_by("-birth_date", "-id")[:15])
    incomplete = list(
        Dog.objects.in_kennel().filter(Q(sire__isnull=True) | Q(dam__isnull=True)).order_by("name")[:30]
    )
    return [
        _stat("p_in_kennel", 1, "سگ در مجموعه", counts["n_in_kennel"], dog_list + "?status=in_kennel"),
        _stat("p_ready", 2, "مولد آماده جفت‌گیری", counts["n_ready"], dog_list + "?role=breeder_ready"),
        _stat("p_for_sale", 3, "قابل فروش", counts["n_for_sale"], reverse("pedigree:sales_list"),
              hint=f"{counts['n_contact_on']} دکمهٔ تماس فعال"),
        _stat("p_litters", 5, "زایمان ثبت‌شده", Litter.objects.count(), reverse("pedigree:litter_list")),
        {"key": "p_due", "size": "box", "order": 20, "template": "pedigree/widgets/due.html",
         "context": {"events": due, "today": today}},
        {"key": "p_for_sale", "size": "box", "order": 30, "template": "pedigree/widgets/for_sale.html",
         "context": {"dogs": for_sale}},
        {"key": "p_litters", "size": "box", "order": 50, "template": "pedigree/widgets/litters.html",
         "context": {"litters": recent_litters}},
        {"key": "p_recent", "size": "box", "order": 60, "template": "pedigree/widgets/recent.html",
         "context": {"dogs": recent_dogs}},
        {"key": "p_incomplete", "size": "full", "order": 70, "template": "pedigree/widgets/incomplete.html",
         "context": {"dogs": incomplete}},
    ]
