from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.pedigree.forms import DogForm
from apps.pedigree.models import Breed, Dog, Variety
from apps.pedigree.selectors import group_dogs_by_variety, public_dogs, split_dogs_by_role

from .factories import make_dog


class PublicDogFormTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.viewer = User.objects.create_user("v", password="pw", role="viewer")
        cls.editor = User.objects.create_user("e", password="pw", role="editor")

    def test_is_public_field_present_in_dog_form(self):
        form = DogForm()
        self.assertIn("is_public", form.fields)

    def test_editor_can_toggle_is_public_via_panel_form(self):
        self.client.force_login(self.editor)
        r = self.client.post(
            reverse("pedigree:dog_create"),
            {
                "name": "PublicPup",
                "sex": "M",
                "status": "in_kennel",
                "role": "puppy_for_sale",
                "is_public": "on",
                "country_of_origin": "ایران",
            },
        )
        self.assertEqual(r.status_code, 302)
        dog = Dog.objects.get(name="PublicPup")
        self.assertTrue(dog.is_public)

        r = self.client.post(
            reverse("pedigree:dog_update", args=[dog.pk]),
            {
                "name": "PublicPup",
                "sex": "M",
                "status": "in_kennel",
                "role": "puppy_for_sale",
                "country_of_origin": "ایران",
            },
        )
        self.assertEqual(r.status_code, 302)
        dog.refresh_from_db()
        self.assertFalse(dog.is_public)


class PublicDogSelectorTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.pit = Breed.objects.create(name="پیت‌بول", sort_order=0)
        cls.dob = Breed.objects.create(name="دوبرمن", sort_order=1)
        cls.apbt = Variety.objects.create(breed=cls.pit, name="APBT", sort_order=0)
        cls.bully = Variety.objects.create(breed=cls.pit, name="بولی", sort_order=1)
        cls.euro = Variety.objects.create(breed=cls.dob, name="اروپایی", sort_order=0)

        cls.pub_breeder = make_dog("Sire1", "M", breed=cls.pit, variety=cls.apbt, role="breeder_ready", is_public=True)
        cls.pub_resting = make_dog("Dam1", "F", breed=cls.pit, variety=cls.apbt, role="breeder_resting", is_public=True)
        cls.pub_puppy_sale = make_dog("Pup1", "M", breed=cls.pit, variety=cls.bully, role="puppy_for_sale", is_public=True)
        cls.pub_puppy_keep = make_dog("Pup2", "F", breed=cls.pit, variety=cls.bully, role="puppy_not_for_sale", is_public=True)
        cls.pub_neutered = make_dog("Neut1", "M", breed=cls.dob, variety=cls.euro, role="neutered", is_public=True)
        cls.pub_no_var = make_dog("NoVar", "F", breed=cls.dob, is_public=True)
        cls.private_dog = make_dog("Secret", "M", breed=cls.pit, variety=cls.apbt, role="breeder_ready", is_public=False)

    def test_public_dogs_excludes_non_public_and_filters_by_breed_or_variety(self):
        all_pub = list(public_dogs())
        self.assertNotIn(self.private_dog, all_pub)
        self.assertEqual(len(all_pub), 6)

        pit_dogs = list(public_dogs(breed=self.pit))
        self.assertEqual({d.pk for d in pit_dogs}, {self.pub_breeder.pk, self.pub_resting.pk, self.pub_puppy_sale.pk, self.pub_puppy_keep.pk})

        bully_dogs = list(public_dogs(variety=self.bully.pk))
        self.assertEqual({d.pk for d in bully_dogs}, {self.pub_puppy_sale.pk, self.pub_puppy_keep.pk})

    def test_split_dogs_by_role(self):
        split = split_dogs_by_role(public_dogs())
        self.assertEqual([d.name for d in split["breeders"]], ["Dam1", "Sire1"])
        self.assertEqual([d.name for d in split["puppies"]], ["Pup1", "Pup2"])
        self.assertEqual({d.name for d in split["others"]}, {"Neut1", "NoVar"})

    def test_group_dogs_by_variety(self):
        grouped = group_dogs_by_variety(public_dogs())
        keys = list(grouped.keys())
        self.assertEqual(keys, [self.apbt, self.bully, self.euro, None])
        self.assertEqual([d.name for d in grouped[self.apbt]], ["Dam1", "Sire1"])
        self.assertEqual([d.name for d in grouped[self.bully]], ["Pup1", "Pup2"])
        self.assertEqual([d.name for d in grouped[self.euro]], ["Neut1"])
        self.assertEqual([d.name for d in grouped[None]], ["NoVar"])
