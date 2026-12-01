import datetime as dt

import jdatetime
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.breeding.models import Mating
from apps.pedigree.models import Dog, Litter
from apps.pedigree.tests.factories import make_dog

D = dt.date


class GestationTests(TestCase):
    def setUp(self):
        self.sire, self.dam = make_dog("S", "M"), make_dog("D", "F")

    def test_expected_due_uses_gestation_days_and_window(self):
        m = Mating.objects.create(sire=self.sire, dam=self.dam, mated_on=D(2026, 1, 1), gestation_days=61)
        self.assertEqual(m.expected_due, D(2026, 1, 1) + dt.timedelta(days=61))
        self.assertEqual(m.due_window, (D(2026, 1, 1) + dt.timedelta(days=58), D(2026, 1, 1) + dt.timedelta(days=68)))
        self.assertEqual(Mating(mated_on=D(2026, 1, 1)).expected_due, D(2026, 1, 1) + dt.timedelta(days=63))

    def test_gestation_days_range_validated(self):
        for days in (30, 54, 71, 100):
            m = Mating(sire=self.sire, dam=self.dam, mated_on=D(2026, 1, 1), gestation_days=days)
            with self.assertRaises(ValidationError) as cm:
                m.full_clean()
            self.assertIn("gestation_days", cm.exception.message_dict, days)
        for days in (55, 63, 70):
            Mating(sire=self.sire, dam=self.dam, mated_on=D(2026, 1, 1), gestation_days=days).full_clean()

    def test_litter_birth_must_be_50_to_75_days_after_mating(self):
        base = D(2026, 1, 1)
        for delta, ok in ((49, False), (50, True), (63, True), (75, True), (76, False), (-3, False)):
            litter = Litter(sire=self.sire, dam=self.dam, mating_date=base, birth_date=base + dt.timedelta(days=delta))
            if ok:
                litter.full_clean()
                self.assertEqual(litter.gestation_days, delta)
            else:
                with self.assertRaises(ValidationError) as cm:
                    litter.full_clean()
                self.assertIn("birth_date", cm.exception.message_dict, delta)

    def test_usual_range_flag(self):
        base = D(2026, 1, 1)
        self.assertTrue(Litter(mating_date=base, birth_date=base + dt.timedelta(days=63)).gestation_is_usual)
        self.assertFalse(Litter(mating_date=base, birth_date=base + dt.timedelta(days=55)).gestation_is_usual)
        self.assertIsNone(Litter().gestation_days)

    def test_mating_validates_linked_litter_window(self):
        litter = Litter.objects.create(sire=self.sire, dam=self.dam, birth_date=D(2026, 6, 1))
        with self.assertRaises(ValidationError) as cm:
            Mating(sire=self.sire, dam=self.dam, mated_on=D(2026, 1, 1), litter=litter).full_clean()
        self.assertIn("litter", cm.exception.message_dict)

    def test_status_litter_requires_a_litter(self):
        with self.assertRaises(ValidationError) as cm:
            Mating(sire=self.sire, dam=self.dam, mated_on=D(2026, 1, 1), status="litter").full_clean()
        self.assertIn("status", cm.exception.message_dict)


class LitterCountsAndCodeTests(TestCase):
    def setUp(self):
        self.sire, self.dam = make_dog("S", "M"), make_dog("D", "F")

    def test_sex_counts_must_match_born_alive(self):
        ok = Litter(sire=self.sire, dam=self.dam, born_alive=6, males=4, females=2)
        ok.full_clean()
        bad = Litter(sire=self.sire, dam=self.dam, born_alive=6, males=4, females=3)
        with self.assertRaises(ValidationError):
            bad.full_clean()
        partial_ok = Litter(sire=self.sire, dam=self.dam, born_alive=6, males=4)
        partial_ok.full_clean()
        too_many = Litter(sire=self.sire, dam=self.dam, born_alive=3, males=4)
        with self.assertRaises(ValidationError):
            too_many.full_clean()

    def test_code_auto_generated_per_jalali_year_and_unique(self):
        birth = D(2026, 6, 1)
        year = jdatetime.date.fromgregorian(date=birth).year
        a = Litter.objects.create(sire=self.sire, dam=self.dam, birth_date=birth)
        b = Litter.objects.create(sire=self.sire, dam=self.dam, birth_date=birth)
        self.assertEqual((a.code, b.code), (f"L-{year}-01", f"L-{year}-02"))
        c = Litter.objects.create(sire=self.sire, dam=self.dam, birth_date=birth, code="CUSTOM")
        self.assertEqual(c.code, "CUSTOM")
        b.delete()
        d = Litter.objects.create(sire=self.sire, dam=self.dam, birth_date=birth)
        self.assertNotEqual(d.code, a.code)
        self.assertTrue(d.code.startswith(f"L-{year}-"))

    def test_registered_and_missing_puppies(self):
        litter = Litter.objects.create(sire=self.sire, dam=self.dam, born_alive=5)
        make_dog("P1", "M", sire=self.sire, dam=self.dam, litter=litter)
        litter = Litter.objects.prefetch_related("puppies").get(pk=litter.pk)
        self.assertEqual((litter.registered_puppies, litter.missing_puppies), (1, 4))
        self.assertIsNone(Litter(born_alive=None).missing_puppies)


class SyncFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_pedigree", verbosity=0)
        cls.editor = User.objects.create_user("e", password="pw", role="editor")
        cls.viewer = User.objects.create_user("v", password="pw", role="viewer")

    def setUp(self):
        self.client.force_login(self.editor)
        self.sire, self.dam = make_dog("Rocky", "M"), make_dog("Bella", "F")
        self.mating = Mating.objects.create(sire=self.sire, dam=self.dam, mated_on=D(2026, 1, 1))

    def post_litter(self, **kw):
        data = {"sire": self.sire.pk, "dam": self.dam.pk, "birth_date": "2026-03-05", "born_alive": 5,
                "stillborn": 0, "mating": self.mating.pk}
        data.update(kw)
        return self.client.post(reverse("pedigree:litter_create"), data)

    def test_form_fills_parents_and_date_from_mating(self):
        r = self.post_litter(sire="", dam="")
        self.assertEqual(r.status_code, 302, r.context["form"].errors if r.context else "")
        litter = Litter.objects.get()
        self.assertEqual((litter.sire, litter.dam, litter.mating_date), (self.sire, self.dam, D(2026, 1, 1)))
        self.assertEqual(litter.gestation_days, 63)
        self.mating.refresh_from_db()
        self.assertEqual((self.mating.status, self.mating.litter), ("litter", litter))
        self.assertRedirects(r, reverse("pedigree:litter_puppies", args=[litter.pk]), fetch_redirect_response=False)

    def test_mismatches_are_rejected(self):
        other = make_dog("Other", "M")
        r = self.post_litter(sire=other.pk)
        self.assertEqual(r.status_code, 200)
        self.assertIn("sire", r.context["form"].errors)
        r = self.post_litter(mating_date="2026-01-05")
        self.assertIn("mating_date", r.context["form"].errors)
        r = self.post_litter(birth_date="2026-06-30")  # ۱۸۰ روز بعد
        self.assertIn("birth_date", r.context["form"].errors)
        self.assertFalse(Litter.objects.exists())

    def test_birth_date_and_born_alive_required_in_form(self):
        r = self.post_litter(birth_date="", born_alive="")
        self.assertEqual(r.status_code, 200)
        self.assertEqual({"birth_date", "born_alive"} & set(r.context["form"].errors), {"birth_date", "born_alive"})

    def test_only_unlinked_matings_are_offered_and_auto_data_attrs(self):
        done = Mating.objects.create(sire=self.sire, dam=self.dam, mated_on=D(2025, 1, 1))
        Litter.objects.create(sire=self.sire, dam=self.dam, birth_date=D(2025, 3, 5), mating_date=D(2025, 1, 1))
        done.litter = Litter.objects.get()
        done.save()
        page = self.client.get(reverse("pedigree:litter_create"))
        qs = list(page.context["form"].fields["mating"].queryset)
        self.assertEqual(qs, [self.mating])
        self.assertContains(page, f'data-date="{self.mating.mated_on.isoformat()}"')

    def test_changing_mating_unlinks_the_old_one(self):
        self.post_litter()
        litter = Litter.objects.get()
        second = Mating.objects.create(sire=self.sire, dam=self.dam, mated_on=D(2026, 1, 2))
        r = self.client.post(reverse("pedigree:litter_update", args=[litter.pk]), {
            "sire": self.sire.pk, "dam": self.dam.pk, "mating_date": "2026-01-02", "birth_date": "2026-03-05",
            "born_alive": 5, "stillborn": 0, "mating": second.pk, "code": litter.code})
        self.assertEqual(r.status_code, 302, r.context["form"].errors if r.context else "")
        self.mating.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual((self.mating.status, self.mating.litter), ("pending", None))
        self.assertEqual((second.status, second.litter), ("litter", litter))

    def test_deleting_litter_reopens_mating(self):
        self.post_litter()
        Litter.objects.get().delete()
        self.mating.refresh_from_db()
        self.assertEqual((self.mating.status, self.mating.litter), ("pending", None))

    def test_litter_without_mating_still_works(self):
        r = self.client.post(reverse("pedigree:litter_create"), {
            "sire": self.sire.pk, "dam": self.dam.pk, "mating_date": "2026-02-01", "birth_date": "2026-04-05",
            "born_alive": 4, "stillborn": 1, "males": 2, "females": 2, "whelp_method": "natural"})
        self.assertEqual(r.status_code, 302, r.context["form"].errors if r.context else "")
        self.assertEqual(Litter.objects.get().whelp_method, "natural")
        self.mating.refresh_from_db()
        self.assertEqual(self.mating.status, "pending")

    def test_mating_form_hides_litter_status_and_shows_preview(self):
        page = self.client.get(reverse("breeding:mating_create"))
        values = [v for v, _ in page.context["form"].fields["status"].choices]
        self.assertNotIn("litter", values)
        self.assertContains(page, 'id="due-preview"')
        self.assertContains(page, "gestation_days")

    def test_mating_form_saves_gestation_days(self):
        r = self.client.post(reverse("breeding:mating_create"), {
            "sire": self.sire.pk, "dam": self.dam.pk, "mated_on": "2026-05-01", "gestation_days": 60,
            "method": "ai", "status": "pending"})
        self.assertEqual(r.status_code, 302, r.context["form"].errors if r.context else "")
        m = Mating.objects.get(mated_on=D(2026, 5, 1))
        self.assertEqual((m.gestation_days, m.method), (60, "ai"))

    def test_quick_status_actions(self):
        url = reverse("breeding:mating_status", args=[self.mating.pk])
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.post(url, {"status": "pregnant"}).status_code, 403)
        self.client.force_login(self.editor)
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.post(url, {"status": "pregnant"})
        self.mating.refresh_from_db()
        self.assertEqual(self.mating.status, "pregnant")
        self.assertEqual(self.mating.pregnancy_confirmed_on, dt.date.today())
        self.client.post(url, {"status": "not_pregnant"})
        self.mating.refresh_from_db()
        self.assertEqual(self.mating.status, "not_pregnant")
        r = self.client.post(url, {"status": "litter"}, follow=True)  # از این راه نمی‌شود
        self.assertContains(r, "نامعتبر")
        self.mating.refresh_from_db()
        self.assertEqual(self.mating.status, "not_pregnant")

    def test_quick_status_blocked_once_litter_exists(self):
        self.post_litter()
        r = self.client.post(reverse("breeding:mating_status", args=[self.mating.pk]), {"status": "pending"}, follow=True)
        self.assertContains(r, "زایمان ثبت شده")
        self.mating.refresh_from_db()
        self.assertEqual(self.mating.status, "litter")

    def test_detail_pages_show_window_and_gestation(self):
        page = self.client.get(self.mating.get_absolute_url())
        self.assertContains(page, "بازهٔ معمول")
        self.assertContains(page, "ثبت سریع نتیجه")
        self.post_litter()
        page = self.client.get(self.mating.get_absolute_url())
        self.assertContains(page, "63 روز بعد از جفت‌گیری")
        self.assertNotContains(page, "ثبت سریع نتیجه")
        litter = Litter.objects.get()
        page = self.client.get(litter.get_absolute_url())
        self.assertContains(page, "63 روز")
        self.assertContains(self.client.get(reverse("pedigree:litter_list")), litter.code)


class BulkPuppiesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.editor = User.objects.create_user("e", password="pw", role="editor")
        cls.viewer = User.objects.create_user("v", password="pw", role="viewer")

    def setUp(self):
        from apps.pedigree.models import Breed, Variety

        self.breed = Breed.objects.create(name="پیت‌بول")
        self.variety = Variety.objects.create(breed=self.breed, name="APBT")
        self.sire = make_dog("S", "M")
        self.dam = make_dog("D", "F", breed=self.breed, variety=self.variety)
        self.litter = Litter.objects.create(sire=self.sire, dam=self.dam, birth_date=D(2026, 3, 5), born_alive=3)
        self.url = reverse("pedigree:litter_puppies", args=[self.litter.pk])

    def post(self, rows, role="", total=None):
        data = {"form-TOTAL_FORMS": total or len(rows), "form-INITIAL_FORMS": 0, "form-MIN_NUM_FORMS": 0,
                "form-MAX_NUM_FORMS": 1000, "role": role}
        for i, (name, sex) in enumerate(rows):
            data[f"form-{i}-name"], data[f"form-{i}-sex"] = name, sex
        return self.client.post(self.url, data)

    def test_permissions_and_default_rows(self):
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.client.force_login(self.editor)
        page = self.client.get(self.url)
        self.assertEqual(page.status_code, 200)
        self.assertEqual(len(page.context["formset"].forms), 3)  # به‌اندازهٔ زنده‌متولدِ باقی‌مانده

    def test_creates_puppies_with_parents_breed_birthdate(self):
        self.client.force_login(self.editor)
        r = self.post([("Max", "M"), ("Luna", "F"), ("", "")], role="puppy_for_sale")
        self.assertEqual(r.status_code, 302)
        pups = Dog.objects.filter(litter=self.litter).order_by("name")
        self.assertEqual([p.name for p in pups], ["Luna", "Max"])
        for p in pups:
            self.assertEqual((p.sire, p.dam, p.birth_date, p.breed, p.variety), (self.sire, self.dam, D(2026, 3, 5), self.breed, self.variety))
            self.assertEqual(p.role, "puppy_for_sale")
            self.assertTrue(p.for_sale)
            self.assertEqual(p.created_by, self.editor)
        page = self.client.get(self.url)
        self.assertEqual(len(page.context["formset"].forms), 1)  # یک توله باقی مانده

    def test_cannot_exceed_born_alive(self):
        self.client.force_login(self.editor)
        r = self.post([("a", "M"), ("b", "M"), ("c", "F"), ("d", "F")])
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "بیشتر می‌شود")
        self.assertFalse(Dog.objects.filter(litter=self.litter).exists())

    def test_row_needs_name_and_sex_together_and_something_filled(self):
        self.client.force_login(self.editor)
        r = self.post([("OnlyName", "")])
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Dog.objects.filter(litter=self.litter).exists())
        r = self.post([("", "")])
        self.assertContains(r, "حداقل یک توله")

    def test_all_or_nothing_when_a_puppy_is_invalid(self):
        self.client.force_login(self.editor)
        Dog.objects.filter(pk=self.sire.pk).update(birth_date=D(2026, 6, 1))  # پدر بعد از توله متولد شده
        r = self.post([("Max", "M")])
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Dog.objects.filter(litter=self.litter).exists())

    def test_breed_falls_back_to_sire(self):
        sire_breed = self.breed
        Dog.objects.filter(pk=self.sire.pk).update(breed=sire_breed)
        Dog.objects.filter(pk=self.dam.pk).update(breed=None, variety=None)
        self.client.force_login(self.editor)
        self.post([("Max", "M")])
        self.assertEqual(Dog.objects.get(name="Max").breed, sire_breed)
