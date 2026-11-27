from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings

from apps.pedigree.models import Dog, DogMedia, Litter

from .factories import make_dog


class DogValidationTests(TestCase):
    def test_sire_must_be_male(self):
        female = make_dog("F", "F")
        dog = Dog(name="x", sex="M", sire=female)
        with self.assertRaises(ValidationError) as cm:
            dog.full_clean()
        self.assertIn("sire", cm.exception.message_dict)

    def test_dam_must_be_female(self):
        male = make_dog("M", "M")
        dog = Dog(name="x", sex="F", dam=male)
        with self.assertRaises(ValidationError) as cm:
            dog.full_clean()
        self.assertIn("dam", cm.exception.message_dict)

    def test_parent_must_be_born_before(self):
        import datetime as dt

        sire = make_dog("S", "M", birth_date=dt.date(2024, 1, 1))
        dog = Dog(name="x", sex="M", sire=sire, birth_date=dt.date(2023, 1, 1))
        with self.assertRaises(ValidationError):
            dog.full_clean()

    def test_cycle_rejected_on_clean(self):
        gs = make_dog("GS", "M")
        son = make_dog("Son", "M", sire=gs)
        gs.sire = son  # پدرِ پدر = پسر → چرخه
        with self.assertRaises(ValidationError):
            gs.full_clean()

    def test_db_constraint_dog_not_own_sire(self):
        d = make_dog("D", "M")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Dog.objects.filter(pk=d.pk).update(sire=d)

    def test_blank_microchip_stored_as_null_so_unique_ok(self):
        make_dog("A", "M", microchip="")
        make_dog("B", "M", microchip="")  # نباید IntegrityError بدهد
        self.assertEqual(Dog.objects.filter(microchip__isnull=True).count(), 2)

    def test_litter_fills_parents(self):
        s, d = make_dog("S", "M"), make_dog("D", "F")
        litter = Litter.objects.create(code="L1", sire=s, dam=d)
        pup = Dog(name="pup", sex="F", litter=litter)
        pup.full_clean()
        self.assertEqual((pup.sire_id, pup.dam_id), (s.pk, d.pk))

    def test_search_by_microchip_and_name(self):
        make_dog("Rocky", "M", microchip="123456789")
        self.assertEqual(Dog.objects.search("rock").count(), 1)
        self.assertEqual(Dog.objects.search("4567").count(), 1)


class MediaTests(TestCase):
    def setUp(self):
        self.dog = make_dog("D", "M")

    def test_only_one_cover(self):
        a = DogMedia.objects.create(dog=self.dog, url="https://x.test/a.jpg", is_cover=True)
        b = DogMedia.objects.create(dog=self.dog, url="https://x.test/b.jpg", is_cover=True)
        a.refresh_from_db()
        self.assertFalse(a.is_cover)
        self.assertTrue(b.is_cover)

    @override_settings(MEDIA_ALLOWED_HOSTS=["bucket.s3.amazonaws.com"])
    def test_host_whitelist(self):
        ok = DogMedia(dog=self.dog, url="https://bucket.s3.amazonaws.com/a.jpg")
        ok.full_clean()
        bad = DogMedia(dog=self.dog, url="https://evil.test/a.jpg")
        with self.assertRaises(ValidationError):
            bad.full_clean()

    def test_video_cannot_be_cover(self):
        v = DogMedia(dog=self.dog, kind="video", url="https://x.test/v.mp4", is_cover=True)
        with self.assertRaises(ValidationError):
            v.full_clean()
