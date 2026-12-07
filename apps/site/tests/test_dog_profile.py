from datetime import date

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.pedigree.models import (
    Breed, Disease, DogDisease, DogMedia, DogOwnership, DogRegistration, DogTitle, HealthRecord, HealthTestType,
    Interest, Litter, MedicalEvent, PersonalityTag, Person, Registry, TemperamentProfile, TemperamentTest, Variety,
)
from apps.pedigree.tests.factories import make_dog

SECRETS = [
    "SECRET-NOTE", "SECRET-ROLE", "9999000111", "TATTOO-X", "SECRET-LAB", "SECRET-LAB-NOTE", "SECRET-VET",
    "SECRET-DISEASE-NOTE", "SECRET-MED", "SECRET-BEHAVIOR", "SECRET-INCIDENT", "SECRET-TRIGGER", "SECRET-TRAINING",
    "SECRET-OWNER", "09129990000", "987654321", "SECRET-ASSESSOR", "SECRET-DOC", "SECRET-EVALUATOR",
]


def url(dog):
    return reverse("site:dog_detail", args=[dog.slug])


class DogProfileBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.breed = Breed.objects.create(name="نژاد تست")
        cls.variety = Variety.objects.create(breed=cls.breed, name="زیررده تست")


class PedigreePrivacyTests(DogProfileBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        kw = {"breed": cls.breed, "variety": cls.variety}
        cls.public_sire = make_dog("PublicSire", "M", is_public=True, **kw)
        cls.private_dam = make_dog("PrivateDam", "F", is_public=False, call_name="PRIVATE-CALL",
                                   notes="PRIVATE-DAM-NOTE", **kw)
        DogMedia.objects.create(dog=cls.private_dam, kind="photo", url="https://example.test/private-dam.jpg",
                                is_cover=True)
        cls.private_grandsire = make_dog("PrivateGrandsire", "M", is_public=False, **kw)
        cls.public_granddam = make_dog("PublicGranddam", "F", is_public=True, **kw)
        cls.public_sire.sire = cls.private_grandsire
        cls.public_sire.dam = cls.public_granddam
        cls.public_sire.save()
        cls.dog = make_dog("MainDog", "F", sire=cls.public_sire, dam=cls.private_dam, is_public=True, **kw)

    def test_non_public_profile_is_404(self):
        self.assertEqual(self.client.get(url(self.private_dam)).status_code, 404)
        self.assertEqual(self.client.get(url(self.private_grandsire)).status_code, 404)

    def test_private_ancestor_name_is_shown_without_link(self):
        r = self.client.get(url(self.dog))
        self.assertContains(r, "PrivateDam")
        self.assertContains(r, "PrivateGrandsire")
        self.assertNotContains(r, f'href="{url(self.private_dam)}"')
        self.assertNotContains(r, f'href="{url(self.private_grandsire)}"')

    def test_public_ancestor_name_is_shown_with_link(self):
        r = self.client.get(url(self.dog))
        self.assertContains(r, f'href="{url(self.public_sire)}"')
        self.assertContains(r, f'href="{url(self.public_granddam)}"')
        self.assertContains(r, "PublicSire")

    def test_nothing_else_about_private_ancestor_leaks(self):
        r = self.client.get(url(self.dog))
        for leak in ["PRIVATE-CALL", "PRIVATE-DAM-NOTE", "private-dam.jpg"]:
            self.assertNotContains(r, leak)
        # the private dog's id/URL does not appear anywhere in the page
        self.assertNotContains(r, reverse("site:dog_detail", args=[self.private_dam.slug]))

    def test_unknown_parent_is_marked_unknown(self):
        loner = make_dog("Loner", "M", is_public=True, breed=self.breed)
        self.assertContains(self.client.get(url(loner)), "نامشخص")


class DogProfileContentTests(DogProfileBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        kw = {"breed": cls.breed, "variety": cls.variety}
        cls.sire = make_dog("Papa", "M", is_public=True, **kw)
        cls.dam = make_dog("Mama", "F", is_public=True, birth_date=date(2020, 1, 1), nose_color="red",
                           eye_color="قهوه‌ای", markings="لکهٔ سفید", weight_kg=24, height_cm=52,
                           notes="SECRET-NOTE", role_note="SECRET-ROLE", microchip="9999000111",
                           tattoo="TATTOO-X", **kw)
        # internal and private things that must never reach the public page
        person = Person.objects.create(full_name="SECRET-OWNER", phone="09129990000", city="تهران")
        DogOwnership.objects.create(dog=cls.dam, person=person, kind="guardian", from_date=date(2022, 1, 1),
                                    price=987654321)
        hip = HealthTestType.objects.create(name="آزمایش لگن تست")
        HealthRecord.objects.create(dog=cls.dam, test_type=hip, result="normal", grade="A",
                                    tested_on=date(2023, 1, 1), lab="SECRET-LAB", notes="SECRET-LAB-NOTE",
                                    document_url="https://example.test/SECRET-DOC")
        dis = Disease.objects.create(name="بیماری تست")
        DogDisease.objects.create(dog=cls.dam, disease=dis, status="recovered", severity="mild",
                                  diagnosed_on=date(2021, 5, 1), resolved_on=date(2021, 8, 1),
                                  vet="SECRET-VET", notes="SECRET-DISEASE-NOTE")
        MedicalEvent.objects.create(dog=cls.dam, kind="vaccine", title="واکسن هاری تست",
                                    performed_on=date(2024, 2, 1), next_due=date(2025, 2, 1),
                                    vet="SECRET-VET", notes="SECRET-MED")
        MedicalEvent.objects.create(dog=cls.dam, kind="surgery", title="SURGERY-TITLE", performed_on=date(2024, 3, 1))
        TemperamentTest.objects.create(dog=cls.dam, test_name="آزمون رفتار تست", result="passed", score="90",
                                       tested_on=date(2023, 4, 1),
                                       evaluator="SECRET-EVALUATOR", notes="SECRET-MED")
        prof = TemperamentProfile.objects.create(
            dog=cls.dam, energy_level=4, trainability=5, dog_aggression=1, personality_summary="خلاصهٔ اخلاق تست",
            likes="توپ‌بازی تست", dislikes_triggers="SECRET-TRIGGER", behavior_notes="SECRET-BEHAVIOR",
            training_notes="SECRET-TRAINING", incident_log="SECRET-INCIDENT", assessed_by="SECRET-ASSESSOR",
        )
        prof.personality_tags.set([PersonalityTag.objects.create(name="برچسب اخلاق تست")])
        prof.interests.set([Interest.objects.create(name="علاقهٔ تست")])
        DogTitle.objects.create(dog=cls.dam, title="عنوان تست", category="sport", awarded_on=date(2023, 6, 1))
        DogRegistration.objects.create(dog=cls.dam, registry=Registry.objects.create(name="مرجع تست"), number="REG-123")
        # two litters: 4 + 3 puppies born alive
        Litter.objects.create(code="L-T1", sire=cls.sire, dam=cls.dam, mating_date=date(2022, 1, 1),
                              birth_date=date(2022, 3, 5), born_alive=4)
        Litter.objects.create(code="L-T2", sire=cls.sire, dam=cls.dam, mating_date=date(2023, 1, 1),
                              birth_date=date(2023, 3, 5), born_alive=3)
        cls.public_pup = make_dog("PublicPup", "F", sire=cls.sire, dam=cls.dam, is_public=True, **kw)
        cls.hidden_pup = make_dog("HiddenPup", "M", sire=cls.sire, dam=cls.dam, is_public=False, **kw)

    def test_whitelisted_data_is_shown(self):
        r = self.client.get(url(self.dam))
        for text in [
            "قهوه‌ای", "لکهٔ سفید", "۲۴ کیلوگرم", "۵۲ سانتی‌متر",                      # appearance
            "خلاصهٔ اخلاق تست", "برچسب اخلاق تست", "علاقهٔ تست", "توپ‌بازی تست",        # temperament
            "آزمایش لگن تست", "بیماری تست", "واکسن هاری تست", "آزمون رفتار تست",         # health
            "عنوان تست", "مرجع تست", "REG-۱۲۳",                                          # titles/registrations
        ]:
            self.assertContains(r, text)

    def test_only_vaccines_are_listed_from_medical_events(self):
        self.assertNotContains(self.client.get(url(self.dam)), "SURGERY-TITLE")

    def test_internal_and_private_data_never_appears(self):
        html = self.client.get(url(self.dam)).content.decode()
        for secret in SECRETS:
            self.assertNotIn(secret, html, secret)

    def test_litter_and_puppy_counts(self):
        r = self.client.get(url(self.dam))
        b = r.context["profile"]["breeding"]
        self.assertEqual((b["role"], b["litters"], b["puppies_born_alive"]), ("dam", 2, 7))
        self.assertContains(r, "تعداد زایمان")
        r = self.client.get(url(self.sire))
        b = r.context["profile"]["breeding"]
        self.assertEqual((b["role"], b["litters"], b["puppies_born_alive"]), ("sire", 2, 7))

    def test_only_public_offspring_are_listed(self):
        r = self.client.get(url(self.dam))
        self.assertContains(r, "PublicPup")
        self.assertNotContains(r, "HiddenPup")

    def test_empty_sections_are_hidden(self):
        bare = make_dog("BareDog", "M", is_public=True)
        r = self.client.get(url(bare))
        self.assertEqual(r.status_code, 200)
        for section in ["sec-appearance", "sec-temperament", "sec-health", "sec-breeding", "sec-titles",
                        "sec-offspring"]:
            self.assertNotContains(r, section)
        self.assertContains(r, "sec-pedigree")

    def test_query_count_stays_small(self):
        with CaptureQueriesContext(connection) as ctx:
            self.assertEqual(self.client.get(url(self.dam)).status_code, 200)
        self.assertLess(len(ctx), 40, [q["sql"][:80] for q in ctx.captured_queries])


class ResponsiveMarkupTests(DogProfileBase):
    """No browser here, so these guard the class-level rules that keep pages from overflowing."""

    def test_dog_page_scrolls_the_pedigree_inside_its_own_box(self):
        dog = make_dog("RespDog", "M", is_public=True, breed=self.breed)
        html = self.client.get(url(dog)).content.decode()
        self.assertIn("overflow-x-auto", html)
        self.assertIn("lg:grid-cols-2", html)
        self.assertNotIn("md:grid-cols-2", html)

    def test_contact_button_has_a_mobile_bar_only_when_enabled(self):
        on = make_dog("CanCall", "M", is_public=True, for_sale=True, contact_button_enabled=True,
                      role="puppy_for_sale", birth_date=date(2026, 6, 1))
        off = make_dog("NoCall", "M", is_public=True)
        self.assertContains(self.client.get(url(on)), "fixed inset-x-0 bottom-0")
        self.assertNotContains(self.client.get(url(off)), "fixed inset-x-0 bottom-0")

    def test_blog_search_form_does_not_overflow_on_phones(self):
        html = self.client.get(reverse("site:blog_list")).content.decode()
        self.assertIn("min-w-0", html)
        self.assertIn("w-full", html)
