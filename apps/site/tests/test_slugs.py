from django.core.management import call_command
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from apps.pedigree.models import Breed, Dog, Variety
from apps.pedigree.tests.factories import make_dog


class SlugRoutesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.breed = Breed.objects.create(name="دوبرمن")
        cls.variety = Variety.objects.create(breed=cls.breed, name="اروپایی")
        cls.dog = make_dog("Rex", "M", is_public=True, breed=cls.breed, variety=cls.variety)
        cls.hidden = make_dog("Hidden", "M", is_public=False, breed=cls.breed, variety=cls.variety)

    def test_slug_urls_return_200(self):
        for url in (
            reverse("site:breed_detail", args=[self.breed.slug]),
            reverse("site:variety_detail", args=[self.breed.slug, self.variety.slug]),
            reverse("site:dog_detail", args=[self.dog.slug]),
        ):
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_old_numeric_urls_redirect_301_to_slug_urls(self):
        cases = {
            f"/breeds/{self.breed.pk}/": reverse("site:breed_detail", args=[self.breed.slug]),
            f"/breeds/{self.breed.pk}/varieties/{self.variety.pk}/": reverse(
                "site:variety_detail", args=[self.breed.slug, self.variety.slug]),
            f"/dog/{self.dog.pk}/": reverse("site:dog_detail", args=[self.dog.slug]),
        }
        for old, new in cases.items():
            r = self.client.get(old)
            self.assertEqual(r.status_code, 301, old)
            self.assertEqual(r["Location"], new, old)

    def test_unknown_slug_and_non_public_dog_are_404(self):
        self.assertEqual(self.client.get("/breeds/nope/").status_code, 404)
        self.assertEqual(self.client.get(f"/breeds/{self.breed.slug}/nope/").status_code, 404)
        self.assertEqual(self.client.get("/breeds/nope/" + self.variety.slug + "/").status_code, 404)
        self.assertEqual(self.client.get("/dog/nope/").status_code, 404)
        self.assertEqual(self.client.get(reverse("site:dog_detail", args=[self.hidden.slug])).status_code, 404)
        self.assertEqual(self.client.get(f"/dog/{self.hidden.pk}/").status_code, 404)
        self.assertEqual(self.client.get("/dog/99999/").status_code, 404)
        self.assertEqual(self.client.get("/breeds/99999/").status_code, 404)

    def test_track_url_still_redirects_to_slug_url(self):
        r = self.client.get(f"/track/{self.dog.code}/")
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r["Location"], reverse("site:dog_detail", args=[self.dog.slug]))
        self.assertEqual(self.dog.get_public_url(), f"/track/{self.dog.code}/")

    def test_slug_is_stable_after_rename(self):
        slugs = (self.breed.slug, self.variety.slug, self.dog.slug)
        self.breed.name, self.variety.name, self.dog.name = "نام تازه", "زیررده تازه", "Max"
        self.breed.save(), self.variety.save(), self.dog.save()
        for obj in (self.breed, self.variety, self.dog):
            obj.refresh_from_db()
        self.assertEqual((self.breed.slug, self.variety.slug, self.dog.slug), slugs)

    def test_slug_uniqueness_rules(self):
        first = Breed.objects.create(name="الف", name_en="Mastiff")
        second = Breed.objects.create(name="ب", name_en="mastiff")  # اسلاگ هم‌پایه → پسوند -2
        self.assertEqual((first.slug, second.slug), ("mastiff", "mastiff-2"))
        other = Breed.objects.create(name="ژرمن شپرد")
        a = Variety.objects.create(breed=self.breed, name="الف", name_en="Euro")
        b = Variety.objects.create(breed=other, name="ب", name_en="Euro")  # در نژاد دیگر می‌تواند تکراری باشد
        self.assertEqual((a.slug, b.slug), ("euro", "euro"))
        twin = make_dog("Rex", "F", is_public=True)  # هم‌نام: اسلاگ از کد ساخته می‌شود و برخورد نمی‌کند
        self.assertNotEqual(twin.slug, self.dog.slug)
        self.assertEqual(twin.slug, f"dog-{twin.code.lower()}")

    def test_numeric_name_never_becomes_numeric_slug(self):
        b = Breed.objects.create(name="123")
        self.assertFalse(b.slug.isdigit())
        self.assertEqual(self.client.get(reverse("site:breed_detail", args=[b.slug])).status_code, 200)


class SlugBackfillMigrationTests(TransactionTestCase):
    """seed_pedigree + seed_demo، سپس بازگشت به قبل از اسلاگ و اجرای دوبارهٔ مهاجرت داده."""

    def _migrate(self, target):
        executor = MigrationExecutor(connection)
        executor.migrate([("pedigree", target)])
        return executor.loader.project_state([("pedigree", target)]).apps

    def tearDown(self):
        self._migrate("0018_data_english_slugs")  # دیتابیس تست را به آخرین وضعیت برگردان

    def test_backfill_on_seeded_data(self):
        call_command("seed_pedigree", verbosity=0)
        call_command("seed_demo", verbosity=0)
        n_breeds, n_varieties, n_dogs = Breed.objects.count(), Variety.objects.count(), Dog.objects.count()
        self.assertTrue(n_breeds and n_varieties and n_dogs)

        self._migrate("0014_slugs_add_fields")   # ستون slug حذف می‌شود
        self._migrate("0016_slugs_unique")       # ستون با "" برمی‌گردد و مهاجرت داده پرش می‌کند

        self.assertEqual((Breed.objects.count(), Variety.objects.count(), Dog.objects.count()),
                         (n_breeds, n_varieties, n_dogs))
        for model in (Breed, Variety, Dog):
            slugs = list(model.objects.values_list("slug", flat=True))
            self.assertNotIn("", slugs, model)
            if model is not Variety:
                self.assertEqual(len(set(slugs)), len(slugs), model)
        pairs = list(Variety.objects.values_list("breed_id", "slug"))
        self.assertEqual(len(set(pairs)), len(pairs))
        dog = Dog.objects.first()
        self.assertEqual(self.client.get(f"/dog/{dog.pk}/").status_code, 404)  # عمومی نیست؛ مثل قبل
