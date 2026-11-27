"""ساخت سریع داده‌ی تست (بدون وابستگی خارجی)."""
import itertools

from apps.pedigree.models import Dog

_counter = itertools.count(1)


def make_dog(name=None, sex="M", sire=None, dam=None, **kwargs):
    n = next(_counter)
    return Dog.objects.create(
        name=name or f"Dog{n}", sex=sex, sire=sire, dam=dam, **kwargs
    )
