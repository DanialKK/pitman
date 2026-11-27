from django.core.management.base import BaseCommand
from django.db import transaction

from apps.pedigree import seed_data as S
from apps.pedigree.models import (
    Breed, CoatColor, Disease, HealthTestType, Interest, PersonalityTag, Registry, Variety,
)


class Command(BaseCommand):
    help = "لیست‌های پایه‌ی پیت‌بول (نژادها، رنگ‌ها، آزمایش‌های سلامت، ...) را می‌سازد (idempotent)."

    @transaction.atomic
    def handle(self, *args, **options):
        n = 0
        breeds = {}
        for i, (name, en, desc) in enumerate(S.BREEDS):
            b, created = Breed.objects.get_or_create(name=name, defaults={"name_en": en, "description": desc, "sort_order": i})
            breeds[name] = b
            n += created
        for i, (breed_name, name, en, is_mix, desc) in enumerate(S.VARIETIES):
            _, created = Variety.objects.get_or_create(
                breed=breeds[breed_name], name=name,
                defaults={"name_en": en, "is_mix": is_mix, "description": desc, "sort_order": i},
            )
            n += created
        for i, (name, en, hereditary) in enumerate(S.DISEASES):
            _, created = Disease.objects.get_or_create(name=name, defaults={"name_en": en, "is_hereditary": hereditary, "sort_order": i})
            n += created
        for i, (name, en, hx) in enumerate(S.COLORS):
            _, c = CoatColor.objects.get_or_create(name=name, defaults={"name_en": en, "hex_code": hx, "sort_order": i})
            n += c
        for i, (name, en, country, site) in enumerate(S.REGISTRIES):
            _, c = Registry.objects.get_or_create(name=name, defaults={"name_en": en, "country": country, "website": site, "sort_order": i})
            n += c
        for i, (name, en, cat, rec) in enumerate(S.HEALTH_TESTS):
            _, c = HealthTestType.objects.get_or_create(
                name=name, defaults={"name_en": en, "category": cat, "is_recommended": rec, "sort_order": i}
            )
            n += c
        for i, name in enumerate(S.PERSONALITY_TAGS):
            _, c = PersonalityTag.objects.get_or_create(name=name, defaults={"sort_order": i})
            n += c
        for i, name in enumerate(S.INTERESTS):
            _, c = Interest.objects.get_or_create(name=name, defaults={"sort_order": i})
            n += c
        self.stdout.write(self.style.SUCCESS(f"{n} مورد جدید ساخته شد."))
