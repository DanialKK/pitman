import datetime as dt

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.pedigree.models import (
    Breed, Disease, Dog, DogDisease, DogOwnership, Litter, Person, Variety,
)

from .factories import make_dog


def breed_with_varieties(name="دوبرمن", *variety_names):
    breed = Breed.objects.create(name=name)
    return breed, [Variety.objects.create(breed=breed, name=v) for v in variety_names]


class BreedHierarchyTests(TestCase):
    def test_same_subtype_name_allowed_under_different_breeds(self):
        a, _ = breed_with_varieties("دوبرمن", "اروپایی")
        b, _ = breed_with_varieties("روت‌وایلر", "اروپایی")
        self.assertEqual(Variety.objects.filter(name="اروپایی").count(), 2)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Variety.objects.create(breed=a, name="اروپایی")

    def test_variety_must_belong_to_breed(self):
        dob, (euro,) = breed_with_varieties("دوبرمن", "اروپایی")
        pit, _ = breed_with_varieties("پیت‌بول", "APBT")
        dog = Dog(name="x", sex="M", breed=pit, variety=euro)
        with self.assertRaises(ValidationError) as cm:
            dog.full_clean()
        self.assertIn("variety", cm.exception.message_dict)

    def test_breed_filled_from_variety(self):
        dob, (euro,) = breed_with_varieties("دوبرمن", "اروپایی")
        dog = Dog(name="x", sex="M", variety=euro)
        dog.full_clean()
        self.assertEqual(dog.breed, dob)

    def test_variety_with_dogs_cannot_be_deleted(self):
        dob, (euro,) = breed_with_varieties("دوبرمن", "اروپایی")
        make_dog("D", "M", breed=dob, variety=euro)
        from django.db.models import ProtectedError

        with self.assertRaises(ProtectedError):
            euro.delete()
        with self.assertRaises(ProtectedError):
            dob.delete()


class RoleTests(TestCase):
    def test_properties(self):
        self.assertTrue(make_dog("a", "M", role="puppy_for_sale").is_for_sale)
        self.assertTrue(make_dog("b", "M", role="puppy_not_for_sale").is_puppy)
        self.assertFalse(make_dog("c", "M", role="puppy_not_for_sale").is_for_sale)
        self.assertTrue(make_dog("d", "F", role="neutered").is_neutered)

    def test_neutered_blocks_new_litter_but_not_historic_one(self):
        sire = make_dog("S", "M")
        dam = make_dog("D", "F", role="neutered", neutered_on=dt.date(2024, 1, 1))
        old = Litter(code="L-old", sire=sire, dam=dam, mating_date=dt.date(2023, 5, 1))
        old.full_clean()  # قبل از عقیم‌سازی: مجاز
        new = Litter(code="L-new", sire=sire, dam=dam, mating_date=dt.date(2025, 5, 1))
        with self.assertRaises(ValidationError) as cm:
            new.full_clean()
        self.assertIn("dam", cm.exception.message_dict)

    def test_neutered_without_date_is_always_blocked(self):
        dam = make_dog("D", "F", role="neutered")
        self.assertIsNotNone(dam.breeding_block_reason(dt.date(2020, 1, 1)))
        self.assertIsNone(make_dog("E", "F", role="breeder_ready").breeding_block_reason(dt.date(2025, 1, 1)))


class OwnershipTests(TestCase):
    def setUp(self):
        self.dog = make_dog("D", "M")
        self.a = Person.objects.create(full_name="الف", phone="1")
        self.b = Person.objects.create(full_name="ب", phone="2")

    def test_sale_sets_status_and_is_current(self):
        o = DogOwnership.objects.create(dog=self.dog, person=self.a, kind="sold", from_date=dt.date(2025, 1, 1), price=100)
        self.dog.refresh_from_db()
        self.assertEqual(self.dog.status, "sold")
        self.assertTrue(o.is_current)

    def test_transfer_sets_transferred(self):
        DogOwnership.objects.create(dog=self.dog, person=self.a, kind="transferred", from_date=dt.date(2025, 1, 1))
        self.dog.refresh_from_db()
        self.assertEqual(self.dog.status, "transferred")

    def test_new_current_ownership_closes_previous(self):
        first = DogOwnership.objects.create(dog=self.dog, person=self.a, kind="sold", from_date=dt.date(2025, 1, 1))
        DogOwnership.objects.create(dog=self.dog, person=self.b, kind="sold", from_date=dt.date(2025, 6, 1))
        first.refresh_from_db()
        self.assertEqual(first.to_date, dt.date(2025, 6, 1))
        self.assertEqual(DogOwnership.objects.filter(dog=self.dog, to_date__isnull=True).count(), 1)

    def test_returned_dog_goes_back_to_kennel(self):
        o = DogOwnership.objects.create(dog=self.dog, person=self.a, kind="sold", from_date=dt.date(2025, 1, 1))
        o.to_date = dt.date(2025, 3, 1)
        o.save()
        self.dog.refresh_from_db()
        self.assertEqual(self.dog.status, "in_kennel")

    def test_deleting_current_sale_restores_status(self):
        o = DogOwnership.objects.create(dog=self.dog, person=self.a, kind="sold", from_date=dt.date(2025, 1, 1))
        o.delete()
        self.dog.refresh_from_db()
        self.assertEqual(self.dog.status, "in_kennel")

    def test_guardian_does_not_change_status(self):
        DogOwnership.objects.create(dog=self.dog, person=self.a, kind="guardian", from_date=dt.date(2025, 1, 1))
        self.dog.refresh_from_db()
        self.assertEqual(self.dog.status, "in_kennel")

    def test_validation(self):
        o = DogOwnership(dog=self.dog, person=self.a, kind="transferred", from_date=dt.date(2025, 1, 1), price=5)
        with self.assertRaises(ValidationError):
            o.full_clean()
        o = DogOwnership(dog=self.dog, person=self.a, kind="sold", from_date=dt.date(2025, 5, 1), to_date=dt.date(2025, 1, 1))
        with self.assertRaises(ValidationError):
            o.full_clean()

    def test_current_ownership_property_and_search_by_owner(self):
        DogOwnership.objects.create(dog=self.dog, person=self.a, kind="sold", from_date=dt.date(2025, 1, 1))
        dog = Dog.objects.prefetch_related("ownerships__person").get(pk=self.dog.pk)
        self.assertEqual(dog.current_ownership.person, self.a)
        self.assertEqual(list(Dog.objects.search("الف")), [self.dog])

    def test_person_with_history_cannot_be_deleted(self):
        from django.db.models import ProtectedError

        DogOwnership.objects.create(dog=self.dog, person=self.a, kind="sold", from_date=dt.date(2025, 1, 1))
        with self.assertRaises(ProtectedError):
            self.a.delete()


class DiseaseTests(TestCase):
    def test_validation_and_current(self):
        dis = Disease.objects.create(name="X", is_hereditary=True)
        dog = make_dog("D", "M")
        bad = DogDisease(dog=dog, disease=dis, diagnosed_on=dt.date(2025, 5, 1), resolved_on=dt.date(2025, 1, 1))
        with self.assertRaises(ValidationError):
            bad.full_clean()
        DogDisease.objects.create(dog=dog, disease=dis, status="active")
        DogDisease.objects.create(dog=dog, disease=Disease.objects.create(name="Y"), status="recovered")
        dog = Dog.objects.prefetch_related("diseases__disease").get(pk=dog.pk)
        self.assertEqual([d.disease.name for d in dog.active_diseases], ["X"])


class PanelFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_pedigree", verbosity=0)
        cls.editor = User.objects.create_user("e", password="pw", role="editor")
        cls.admin = User.objects.create_user("a", password="pw", role="admin")

    def test_editor_can_add_disease_but_not_breed(self):
        self.client.force_login(self.editor)
        r = self.client.post(reverse("pedigree:lookup_create", args=["diseases"]),
                             {"name": "بیماری تازه", "sort_order": 0, "is_active": "on"})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(Disease.objects.filter(name="بیماری تازه").exists())
        self.assertEqual(self.client.get(reverse("pedigree:lookup_create", args=["breeds"])).status_code, 403)

    def test_add_disease_to_dog_through_panel(self):
        self.client.force_login(self.editor)
        dog = make_dog("D", "M")
        dis = Disease.objects.first()
        url = reverse("pedigree:child_add", args=[dog.pk, "disease"])
        self.assertEqual(self.client.get(url).status_code, 200)
        r = self.client.post(url, {"disease": dis.pk, "status": "active", "severity": "mild"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(dog.diseases.count(), 1)

    def test_inactive_disease_not_selectable(self):
        self.client.force_login(self.editor)
        dog = make_dog("D", "M")
        dis = Disease.objects.first()
        Disease.objects.filter(pk=dis.pk).update(is_active=False)
        r = self.client.post(reverse("pedigree:child_add", args=[dog.pk, "disease"]), {"disease": dis.pk, "status": "active"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(dog.diseases.count(), 0)

    def test_sell_dog_through_panel_with_new_person(self):
        self.client.force_login(self.editor)
        dog = make_dog("D", "M")
        r = self.client.post(reverse("pedigree:person_create") + "?next=/dogs/",
                             {"full_name": "خریدار", "phone": "0912", "next": "/panel/dogs/"})
        self.assertRedirects(r, "/panel/dogs/", fetch_redirect_response=False)
        person = Person.objects.get(full_name="خریدار")
        r = self.client.post(reverse("pedigree:child_add", args=[dog.pk, "ownership"]),
                             {"person": person.pk, "kind": "sold", "from_date": "2025-03-01", "price": "12000000"})
        self.assertEqual(r.status_code, 302)
        dog.refresh_from_db()
        self.assertEqual(dog.status, "sold")
        page = self.client.get(dog.get_absolute_url())
        self.assertContains(page, "خریدار")
        self.assertContains(self.client.get(reverse("pedigree:person_detail", args=[person.pk])), dog.name)

    def test_create_dog_with_breed_and_variety_and_role(self):
        self.client.force_login(self.editor)
        breed, (euro,) = breed_with_varieties("دوبرمن", "اروپایی")
        r = self.client.post(reverse("pedigree:dog_create"), {
            "name": "Dobi", "sex": "M", "status": "in_kennel", "breed": breed.pk, "variety": euro.pk,
            "role": "breeder_ready", "country_of_origin": "ایران",
        })
        self.assertEqual(r.status_code, 302, r.context["form"].errors if r.context else "")
        dog = Dog.objects.get(name="Dobi")
        self.assertEqual((dog.breed, dog.variety, dog.role), (breed, euro, "breeder_ready"))

    def test_form_rejects_mismatched_variety(self):
        self.client.force_login(self.editor)
        dob, _ = breed_with_varieties("دوبرمن", "اروپایی")
        _, (apbt,) = breed_with_varieties("پیت‌بول۲", "APBT۲")
        r = self.client.post(reverse("pedigree:dog_create"), {
            "name": "Bad", "sex": "M", "status": "in_kennel", "breed": dob.pk, "variety": apbt.pk,
        })
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Dog.objects.filter(name="Bad").exists())

    def test_list_filters_by_breed_and_role(self):
        self.client.force_login(self.editor)
        dob, (euro,) = breed_with_varieties("دوبرمن", "اروپایی")
        make_dog("Dobi", "M", breed=dob, variety=euro, role="puppy_for_sale")
        make_dog("Other", "M", role="breeder_ready")
        r = self.client.get(reverse("pedigree:dog_list"), {"breed": dob.pk})
        self.assertEqual([d.name for d in r.context["dogs"]], ["Dobi"])
        r = self.client.get(reverse("pedigree:dog_list"), {"role": "breeder_ready"})
        self.assertEqual([d.name for d in r.context["dogs"]], ["Other"])
        self.assertContains(self.client.get(reverse("core:dashboard")), "مولد آماده جفت‌گیری")

    def test_people_pages_and_permissions(self):
        p = Person.objects.create(full_name="ز")
        self.client.force_login(self.editor)
        for name in ("person_list", "person_create"):
            self.assertEqual(self.client.get(reverse(f"pedigree:{name}")).status_code, 200)
        self.assertEqual(self.client.get(reverse("pedigree:person_detail", args=[p.pk])).status_code, 200)
        self.assertEqual(self.client.post(reverse("pedigree:person_delete", args=[p.pk])).status_code, 403)
        self.client.force_login(self.admin)
        self.client.post(reverse("pedigree:person_delete", args=[p.pk]))
        self.assertFalse(Person.objects.filter(pk=p.pk).exists())
