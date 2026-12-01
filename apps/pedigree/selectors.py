"""کوئری‌های خواندنی قابل استفادهٔ مجدد (ویوها، گزارش‌ها، API بعدی)."""
from django.db.models import Prefetch

from .models import Dog, DogMedia


def media_prefetch(lookup="media"):
    """رسانه‌ها را همراه storage_config می‌آورد تا ساخت URL کوئری اضافه نزند."""
    return Prefetch(lookup, queryset=DogMedia.objects.select_related("storage_config"))


def dog_list(params) -> "Dog.objects":
    qs = Dog.objects.select_related("breed", "variety", "coat_color", "sire", "dam").prefetch_related(media_prefetch())
    qs = qs.search(params.get("q"))
    if params.get("sex"):
        qs = qs.filter(sex=params["sex"])
    if params.get("status"):
        qs = qs.filter(status=params["status"])
    if params.get("sale") == "for_sale":
        qs = qs.filter(for_sale=True)
    elif params.get("sale") == "contact":
        qs = qs.filter(for_sale=True, contact_button_enabled=True)
    if params.get("role"):
        qs = qs.filter(role=params["role"])
    if params.get("breed"):
        qs = qs.filter(breed_id=getattr(params["breed"], "pk", params["breed"]))
    if params.get("variety"):
        qs = qs.filter(variety_id=getattr(params["variety"], "pk", params["variety"]))
    return qs.order_by("name")


def dog_detail(pk):
    return (
        Dog.objects.select_related("breed", "variety", "bloodline", "coat_color", "sire", "dam", "litter")
        .prefetch_related(
            media_prefetch(), "registrations__registry", "titles", "health_records__test_type",
            "medical_events", "weight_logs", "temperament_tests", "diseases__disease",
            "ownerships__person",
        )
        .get(pk=pk)
    )


def offspring(dog):
    field = "sire" if dog.sex == Dog.Sex.MALE else "dam"
    return Dog.objects.filter(**{field: dog}).order_by("-birth_date", "name")


def siblings(dog):
    from django.db.models import Q

    q = Q()
    if dog.sire_id:
        q |= Q(sire_id=dog.sire_id)
    if dog.dam_id:
        q |= Q(dam_id=dog.dam_id)
    if not q:
        return Dog.objects.none()
    return Dog.objects.filter(q).exclude(pk=dog.pk).order_by("birth_date", "name")


def sales_dogs():
    """سگ‌های قابل فروش مجموعه (توله‌ها و مولدها) برای صفحهٔ «قابل فروش»."""
    return (
        Dog.objects.for_sale()
        .select_related("breed", "variety")
        .prefetch_related(media_prefetch())
        .order_by("name")
    )
