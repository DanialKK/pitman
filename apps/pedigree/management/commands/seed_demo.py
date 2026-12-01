from datetime import date

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.pedigree.models import (
    Breed, Disease, Dog, DogDisease, DogOwnership, HealthRecord, HealthTestType, Interest, Litter, MedicalEvent,
    Person, PersonalityTag, TemperamentProfile, Variety,
)


class Command(BaseCommand):
    help = "داده‌ی نمایشی (کاملاً فرضی) برای دمو به کارفرما؛ ابتدا seed_pedigree اجرا شود."

    @transaction.atomic
    def handle(self, *args, **options):
        if Dog.objects.filter(name="Luna").exists():
            self.stdout.write("داده‌ی دمو از قبل وجود دارد.")
            return
        apbt = Variety.objects.filter(name__contains="APBT").select_related("breed").first()
        breed = apbt.breed if apbt else Breed.objects.first()
        ext = Dog.Status.EXTERNAL

        titan = Dog.objects.create(name="Titan", sex="M", status=ext, breed=breed, variety=apbt, breeder_name="نامشخص")
        daisy = Dog.objects.create(name="Daisy", sex="F", status=ext, breed=breed, variety=apbt, breeder_name="نامشخص")
        zeus = Dog.objects.create(name="Zeus", sex="M", status=ext, breed=breed, variety=apbt, breeder_name="نامشخص")
        rocky = Dog.objects.create(name="Rocky", sex="M", breed=breed, variety=apbt, sire=titan, dam=daisy,
                                   birth_date=date(2021, 3, 2), nose_color="red", weight_kg=28)
        bella = Dog.objects.create(name="Bella", sex="F", breed=breed, variety=apbt, sire=zeus,
                                   birth_date=date(2021, 6, 20), nose_color="red", weight_kg=22)
        litter = Litter.objects.create(code="L-DEMO-01", sire=rocky, dam=bella,
                                       mating_date=date(2024, 4, 1), birth_date=date(2024, 6, 3), born_alive=6)
        luna = Dog.objects.create(name="Luna", call_name="لونا", sex="F", breed=breed, variety=apbt, litter=litter, sire=rocky, dam=bella,
                                  birth_date=date(2024, 6, 3), nose_color="red", weight_kg=18)
        hip = HealthTestType.objects.filter(name__contains="لگن").first()
        if hip:
            HealthRecord.objects.create(dog=rocky, test_type=hip, result="normal", grade="A", tested_on=date(2023, 5, 1))
        MedicalEvent.objects.create(dog=luna, kind="vaccine", title="واکسن هاری",
                                    performed_on=date(2026, 2, 1), next_due=date(2026, 12, 1))
        prof = TemperamentProfile.objects.create(
            dog=luna, energy_level=4, trainability=4, stranger_friendliness=4, child_friendliness=5,
            dog_sociability=4, dog_aggression=1, human_aggression=1, personality_summary="بازیگوش و بغل‌دوست.",
        )
        prof.personality_tags.set(PersonalityTag.objects.filter(name__in=["بازیگوش", "بغل‌دوست"]))
        prof.interests.set(Interest.objects.filter(name__in=["توپ‌بازی", "شنا"]))
        # کاربری سگ‌ها، جفت‌گیری، بیماری و یک توله‌ی فروخته‌شده
        from apps.breeding.models import Mating

        Dog.objects.filter(pk__in=[rocky.pk, bella.pk]).update(role="breeder_ready")
        Dog.objects.filter(pk=luna.pk).update(role="puppy_not_for_sale", role_note="نگه‌داری برای مجموعه")
        Mating.objects.create(sire=rocky, dam=bella, mated_on=date(2024, 4, 1), status="litter", litter=litter)
        Mating.objects.create(sire=rocky, dam=bella, mated_on=date(2025, 2, 10), status="not_pregnant")
        max_dog = Dog.objects.create(name="Max", sex="M", breed=breed, variety=apbt, litter=litter, sire=rocky, dam=bella,
                                     birth_date=date(2024, 6, 3), role="puppy_for_sale")
        buyer = Person.objects.create(full_name="علی رضایی", phone="09120000000", city="تهران")
        DogOwnership.objects.create(dog=max_dog, person=buyer, kind="sold", from_date=date(2024, 9, 1), price=15000000)
        # یک توله‌ی قابل فروش با دکمهٔ تماس فعال + یک مولد قابل فروش بدون دکمه
        Dog.objects.create(name="Coco", sex="F", breed=breed, variety=apbt, litter=litter, sire=rocky, dam=bella,
                           birth_date=date(2024, 6, 3), role="puppy_for_sale", contact_button_enabled=True)
        Dog.objects.create(name="Zeta", sex="F", breed=breed, variety=apbt, role="breeder_ready", for_sale=True,
                           birth_date=date(2022, 1, 10))
        # یک جفت‌گیری در انتظار نتیجه (برای نمایش در داشبورد)
        from datetime import timedelta

        Mating.objects.create(sire=rocky, dam=bella, mated_on=date.today() - timedelta(days=40), status="pregnant")
        from apps.contact.models import ContactMessage

        ContactMessage.objects.create(name="مریم احمدی", phone="09121111111", subject="قیمت توله",
                                      message="سلام، توله Coco هنوز موجود است؟", source="dog",
                                      dog=Dog.objects.get(name="Coco"))
        demodex = Disease.objects.filter(name__contains="دمودکس").first()
        if demodex:
            DogDisease.objects.create(dog=bella, disease=demodex, status="recovered", diagnosed_on=date(2022, 5, 1),
                                      resolved_on=date(2022, 9, 1))
        # محتوای صفحهٔ اصلی (توضیحات، شمارنده‌ها، کارت‌ها)
        from apps.core.models import HomeCard, HomeCounter, KennelSettings

        ks = KennelSettings.load()
        ks.short_description = ks.short_description or "پرورش، آموزش و مشاوره برای سگ‌های پیت‌بول با شجره‌نامهٔ مشخص."
        ks.full_description = ks.full_description or (
            "مجموعهٔ ما با هدف پرورش اصولی و سالم سگ‌های پیت‌بول فعالیت می‌کند.\n"
            "همهٔ سگ‌ها شجره‌نامه، آزمایش سلامت و پروفایل اخلاقی دارند."
        )
        ks.save()
        for i, (title, number, suffix) in enumerate([("سگ‌ها", 120, "+"), ("مربی‌ها", 8, ""), ("رضایتمندی", 98, "٪")]):
            HomeCounter.objects.get_or_create(title=title, defaults={"number": number, "suffix": suffix, "sort_order": i})
        for i, (title, text) in enumerate([
            ("داگ واکر", "پیاده‌روی روزانهٔ ایمن و منظم برای سگ شما، با مربی آموزش‌دیده."),
            ("مشاوره", "مشاورهٔ انتخاب توله، تغذیه، رفتار و برنامهٔ واکسن."),
            ("آموزش فرمان", "آموزش فرمان‌های پایه و اجتماعی‌سازی سگ‌ها."),
        ]):
            HomeCard.objects.get_or_create(title=title, defaults={"text": text, "sort_order": i})
        self.stdout.write(self.style.SUCCESS("داده‌ی نمایشی ساخته شد."))
