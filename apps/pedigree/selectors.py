"""کوئری‌های خواندنی قابل استفادهٔ مجدد (ویوها، گزارش‌ها، API بعدی)."""
from django.db.models import Count, Prefetch, Sum
from django.db.models.functions import Coalesce

from .models import Dog, DogMedia, Litter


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


BREEDER_ROLES = (Dog.Role.BREEDER_READY, Dog.Role.BREEDER_RESTING)
PUPPY_ROLES = (Dog.Role.PUPPY_FOR_SALE, Dog.Role.PUPPY_NOT_FOR_SALE)


def public_dogs(breed=None, variety=None):
    """Return only dogs marked for the public site, optionally filtered by breed or variety."""
    qs = (
        Dog.objects.filter(is_public=True)
        .select_related("breed", "variety", "coat_color")
        .prefetch_related(media_prefetch())
    )
    if breed is not None:
        qs = qs.filter(breed_id=getattr(breed, "pk", breed))
    if variety is not None:
        qs = qs.filter(variety_id=getattr(variety, "pk", variety))
    return qs.order_by("breed__sort_order", "breed__name", "variety__sort_order", "variety__name", "name")


def split_dogs_by_role(dogs):
    """Split dogs into breeders, puppies, and others based on Dog.Role."""
    breeders, puppies, others = [], [], []
    for dog in dogs:
        if dog.role in BREEDER_ROLES:
            breeders.append(dog)
        elif dog.role in PUPPY_ROLES:
            puppies.append(dog)
        else:
            others.append(dog)
    return {"breeders": breeders, "puppies": puppies, "others": others}


def _group_dogs(dogs, field):
    """Group dogs by a related object ("breed" or "variety") in order; dogs without it go under None at the end."""
    groups = {}
    without = []
    for dog in dogs:
        if getattr(dog, f"{field}_id") is None:
            without.append(dog)
        else:
            groups.setdefault(getattr(dog, field), []).append(dog)
    if without:
        groups[None] = without
    return groups


def group_dogs_by_variety(dogs):
    """Group dogs by their Variety in order, placing dogs without a variety under None at the end."""
    return _group_dogs(dogs, "variety")


def group_dogs_by_breed(dogs):
    """Group dogs by their Breed in order, placing dogs without a breed under None at the end."""
    return _group_dogs(dogs, "breed")


def breeding_summary(dog):
    """Recorded litters of a dog (as dam for females, as sire for males) and puppies born alive in them."""
    field = "dam" if dog.sex == Dog.Sex.FEMALE else "sire"
    agg = Litter.objects.filter(**{field: dog}).aggregate(
        litters=Count("pk"), born_alive=Coalesce(Sum("born_alive"), 0),
    )
    return {"role": field, "litters": agg["litters"], "puppies_born_alive": agg["born_alive"]}


def public_offspring(dog):
    """Public offspring only (never exposes non-public dogs)."""
    field = "sire" if dog.sex == Dog.Sex.MALE else "dam"
    return public_dogs().filter(**{field: dog}).order_by("-birth_date", "name")


def public_dog_by_code(code):
    """Public dog by its already-normalized identification code (see services.codes.normalize_code), else None."""
    if not code:
        return None
    return Dog.objects.filter(is_public=True, code=code).only("pk", "code").first()
