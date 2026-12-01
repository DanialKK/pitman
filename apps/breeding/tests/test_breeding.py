import datetime as dt

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.breeding.models import Mating
from apps.breeding.services import dog_breeding_summary, link_litter_to_mating, mating_warnings
from apps.pedigree.models import Disease, DogDisease, HealthRecord, HealthTestType, Litter
from apps.pedigree.tests.factories import make_dog


class MatingModelTests(TestCase):
    def setUp(self):
        self.sire, self.dam = make_dog("S", "M"), make_dog("D", "F")

    def mating(self, **kw):
        data = dict(sire=self.sire, dam=self.dam, mated_on=dt.date(2025, 1, 1))
        data.update(kw)
        return Mating(**data)

    def test_valid_and_expected_due(self):
        m = self.mating()
        m.full_clean()
        m.save()
        self.assertEqual(m.expected_due, dt.date(2025, 1, 1) + dt.timedelta(days=63))
        self.assertTrue(m.is_open)

    def test_sex_checks(self):
        with self.assertRaises(ValidationError) as cm:
            self.mating(sire=self.dam, dam=self.sire).full_clean()
        self.assertEqual(set(cm.exception.message_dict), {"sire", "dam"})

    def test_neutered_blocked(self):
        sire = make_dog("N", "M", role="neutered", neutered_on=dt.date(2024, 1, 1))
        with self.assertRaises(ValidationError) as cm:
            self.mating(sire=sire).full_clean()
        self.assertIn("sire", cm.exception.message_dict)

    def test_mated_before_birth_rejected(self):
        dam = make_dog("Young", "F", birth_date=dt.date(2025, 6, 1))
        with self.assertRaises(ValidationError):
            self.mating(dam=dam).full_clean()

    def test_litter_must_match_pair(self):
        other = Litter.objects.create(code="X", sire=make_dog("S2", "M"), dam=self.dam)
        with self.assertRaises(ValidationError):
            self.mating(litter=other).full_clean()

    def test_linking_litter_sets_status(self):
        litter = Litter.objects.create(code="L", sire=self.sire, dam=self.dam)
        m = self.mating()
        m.save()
        m.litter = litter
        m.save()
        m.refresh_from_db()
        self.assertEqual(m.status, "litter")

    def test_db_constraint_sire_not_dam(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Mating.objects.create(sire=self.sire, dam=self.sire, mated_on=dt.date(2025, 1, 1))


class SummaryTests(TestCase):
    def test_counts_and_rates(self):
        sire, dam = make_dog("S", "M"), make_dog("D", "F")
        litter = Litter.objects.create(code="L1", sire=sire, dam=dam, born_alive=6, stillborn=1)
        litter2 = Litter.objects.create(code="L2", sire=sire, dam=dam, born_alive=4)  # بدون جفت‌گیری ثبت‌شده
        Mating.objects.create(sire=sire, dam=dam, mated_on=dt.date(2024, 1, 1), litter=litter)
        Mating.objects.create(sire=sire, dam=dam, mated_on=dt.date(2024, 8, 1), status="not_pregnant")
        Mating.objects.create(sire=sire, dam=dam, mated_on=dt.date(2025, 5, 1))  # در انتظار
        make_dog("P1", "M", sire=sire, dam=dam, litter=litter)

        for dog in (dam, sire):
            s = dog_breeding_summary(dog)
            self.assertEqual(s["mating_count"], 3)
            self.assertEqual(s["open_count"], 1)
            self.assertEqual(s["litter_count"], 2)
            self.assertEqual(s["born_alive"], 10)
            self.assertEqual(s["stillborn"], 1)
            self.assertEqual(s["puppies_registered"], 1)
            self.assertEqual(s["avg_litter_size"], 5.0)
            self.assertEqual(s["success_rate"], 50)  # ۱ زایمان از ۲ جفت‌گیریِ تصمیم‌گرفته‌شده

    def test_empty(self):
        s = dog_breeding_summary(make_dog("S", "M"))
        self.assertEqual((s["mating_count"], s["litter_count"], s["success_rate"], s["avg_litter_size"]), (0, 0, None, None))


class WarningTests(TestCase):
    def texts(self, sire, dam, level=None):
        return [w.text for w in mating_warnings(sire, dam, dt.date(2025, 6, 1)) if level in (None, w.level)]

    def test_clean_pair_has_no_warnings(self):
        sire = make_dog("S", "M", birth_date=dt.date(2020, 1, 1))
        dam = make_dog("D", "F", birth_date=dt.date(2020, 1, 1))
        self.assertEqual(self.texts(sire, dam), [])

    def test_hereditary_disease_in_both_is_danger(self):
        sire, dam = make_dog("S", "M"), make_dog("D", "F")
        dis = Disease.objects.create(name="HD", is_hereditary=True)
        DogDisease.objects.create(dog=sire, disease=dis, status="active")
        DogDisease.objects.create(dog=dam, disease=dis, status="chronic")
        self.assertTrue(any("هر دو والد بیماری ارثی" in t for t in self.texts(sire, dam, "danger")))

    def test_hereditary_disease_in_one_is_warning_and_recovered_ignored(self):
        sire, dam = make_dog("S", "M"), make_dog("D", "F")
        dis = Disease.objects.create(name="HD", is_hereditary=True)
        DogDisease.objects.create(dog=sire, disease=dis, status="active")
        DogDisease.objects.create(dog=dam, disease=dis, status="recovered")
        self.assertEqual(self.texts(sire, dam, "danger"), [])
        self.assertTrue(any("نر بیماری ارثی" in t for t in self.texts(sire, dam, "warn")))

    def test_both_carriers_is_danger(self):
        sire, dam = make_dog("S", "M"), make_dog("D", "F")
        t = HealthTestType.objects.create(name="NCL4A", category="dna")
        HealthRecord.objects.create(dog=sire, test_type=t, result="carrier")
        HealthRecord.objects.create(dog=dam, test_type=t, result="carrier")
        self.assertTrue(any("هر دو والد در آزمایش" in x for x in self.texts(sire, dam, "danger")))

    def test_high_coi_and_neutered_and_age(self):
        gs, gd = make_dog("GS", "M"), make_dog("GD", "F")
        m = make_dog("m", "M", sire=gs, dam=gd)
        f = make_dog("f", "F", sire=gs, dam=gd)
        self.assertTrue(any("هم‌خونی" in t for t in self.texts(m, f, "danger")))
        neutered = make_dog("N", "M", role="neutered")
        self.assertTrue(any("عقیم" in t for t in self.texts(neutered, f, "danger")))
        old_dam = make_dog("Old", "F", birth_date=dt.date(2015, 1, 1))
        self.assertTrue(any("۸ سال" in t for t in self.texts(gs, old_dam, "warn")))

    def test_recent_litter_and_open_mating_warn(self):
        sire, dam = make_dog("S", "M"), make_dog("D", "F")
        Litter.objects.create(code="L", sire=sire, dam=dam, birth_date=dt.date(2025, 3, 1))
        Mating.objects.create(sire=sire, dam=dam, mated_on=dt.date(2025, 5, 20))
        warns = self.texts(sire, dam, "warn")
        self.assertTrue(any("۶ ماه" in t for t in warns))
        self.assertTrue(any("بدون نتیجه" in t for t in warns))


class BreedingViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_pedigree", verbosity=0)
        cls.viewer = User.objects.create_user("v", password="pw", role="viewer")
        cls.editor = User.objects.create_user("e", password="pw", role="editor")
        cls.admin = User.objects.create_user("a", password="pw", role="admin")

    def setUp(self):
        self.sire, self.dam = make_dog("Rocky", "M"), make_dog("Bella", "F")

    def test_pages_render_and_permissions(self):
        m = Mating.objects.create(sire=self.sire, dam=self.dam, mated_on=dt.date(2025, 1, 1))
        self.client.force_login(self.viewer)
        for url in (reverse("breeding:mating_list"), reverse("breeding:mating_detail", args=[m.pk]),
                    reverse("breeding:mating_check")):
            self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.get(reverse("breeding:mating_create")).status_code, 403)
        self.client.force_login(self.editor)
        for url in (reverse("breeding:mating_create"), reverse("breeding:mating_update", args=[m.pk])):
            self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.post(reverse("breeding:mating_delete", args=[m.pk])).status_code, 403)
        self.client.force_login(self.admin)
        self.client.post(reverse("breeding:mating_delete", args=[m.pk]))
        self.assertFalse(Mating.objects.exists())

    def test_create_mating_shows_warnings(self):
        self.client.force_login(self.editor)
        old = make_dog("Old", "F", birth_date=dt.date(2010, 1, 1))
        r = self.client.post(reverse("breeding:mating_create"), {
            "sire": self.sire.pk, "dam": old.pk, "mated_on": "2025-02-01", "gestation_days": 63,
            "method": "natural", "status": "pending",
        }, follow=True)
        self.assertEqual(Mating.objects.count(), 1)
        self.assertContains(r, "۸ سال")

    def test_neutered_not_offered_and_rejected(self):
        self.client.force_login(self.editor)
        neutered = make_dog("Neut", "M", role="neutered", neutered_on=dt.date(2020, 1, 1))
        r = self.client.post(reverse("breeding:mating_create"), {
            "sire": neutered.pk, "dam": self.dam.pk, "mated_on": "2025-02-01", "gestation_days": 63,
            "method": "natural", "status": "pending",
        })
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Mating.objects.count(), 0)

    def test_check_view(self):
        self.client.force_login(self.viewer)
        r = self.client.get(reverse("breeding:mating_check"), {"sire": self.sire.pk, "dam": self.dam.pk})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "هشدار خاصی پیدا نشد")
        self.assertContains(r, "COI")

    def test_litter_created_from_mating_links_back(self):
        self.client.force_login(self.editor)
        m = Mating.objects.create(sire=self.sire, dam=self.dam, mated_on=dt.date(2025, 1, 1))
        page = self.client.get(reverse("pedigree:litter_create"), {"sire": self.sire.pk, "dam": self.dam.pk, "mating": m.pk})
        form = page.context["form"]
        self.assertEqual(form.initial["mating"], m.pk)  # جفت‌گیری از قبل انتخاب شده و فرم پر می‌شود
        self.assertEqual((form.initial["sire"], form.initial["dam"]), (self.sire.pk, self.dam.pk))
        r = self.client.post(reverse("pedigree:litter_create"), {
            "code": "L-1", "sire": self.sire.pk, "dam": self.dam.pk, "birth_date": "2025-03-05",
            "born_alive": 5, "stillborn": 0, "mating": m.pk,
        })
        self.assertEqual(r.status_code, 302, r.context["form"].errors if r.context else "")
        m.refresh_from_db()
        self.assertEqual(m.status, "litter")
        self.assertEqual(m.litter.code, "L-1")

    def test_link_litter_ignores_wrong_pair_or_bad_id(self):
        m = Mating.objects.create(sire=self.sire, dam=self.dam, mated_on=dt.date(2025, 1, 1))
        other = Litter.objects.create(code="O", sire=make_dog("S2", "M"), dam=self.dam)
        self.assertFalse(link_litter_to_mating(other, m.pk))
        self.assertFalse(link_litter_to_mating(other, "abc"))
        self.assertFalse(link_litter_to_mating(other, None))

    def test_dog_detail_shows_breeding_summary_and_dashboard_widget(self):
        self.client.force_login(self.editor)
        Mating.objects.create(sire=self.sire, dam=self.dam, mated_on=dt.date.today())
        page = self.client.get(self.dam.get_absolute_url())
        self.assertContains(page, "جفت‌گیری و زایمان")
        self.assertContains(self.client.get(reverse("core:dashboard")), "در انتظار نتیجه")
