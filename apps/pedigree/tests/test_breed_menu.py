from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.pedigree.models import Breed, Variety

from .factories import make_dog


class BreedMenuTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.viewer = User.objects.create_user("v", password="pw", role="viewer")
        cls.admin = User.objects.create_user("a", password="pw", role="admin")
        cls.pit = Breed.objects.create(name="پیت‌بول", sort_order=0)
        cls.dob = Breed.objects.create(name="دوبرمن", sort_order=1)
        cls.apbt = Variety.objects.create(breed=cls.pit, name="APBT")
        cls.bully = Variety.objects.create(breed=cls.pit, name="بولی")
        cls.euro = Variety.objects.create(breed=cls.dob, name="اروپایی")
        cls.d1 = make_dog("Rocky", "M", breed=cls.pit, variety=cls.apbt)
        cls.d2 = make_dog("Bully1", "M", breed=cls.pit, variety=cls.bully)
        cls.d3 = make_dog("PitNoSub", "F", breed=cls.pit)
        cls.d4 = make_dog("Dobi", "M", breed=cls.dob, variety=cls.euro)
        cls.d5 = make_dog("Nobreed", "F")

    def setUp(self):
        self.client.force_login(self.viewer)
        self.url = reverse("pedigree:breed_browse")

    def names(self, response):
        return sorted(d.name for d in response.context["dogs"])

    def test_tree_counts(self):
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        by_breed = {n["breed"].name: n for n in r.context["tree"]}
        self.assertEqual(by_breed["پیت‌بول"]["breed"].dog_count, 3)
        self.assertEqual(by_breed["دوبرمن"]["breed"].dog_count, 1)
        self.assertEqual({v.name: v.dog_count for v in by_breed["پیت‌بول"]["varieties"]}, {"APBT": 1, "بولی": 1})
        self.assertEqual(by_breed["پیت‌بول"]["no_variety_count"], 1)
        self.assertEqual(r.context["no_breed_count"], 1)
        self.assertFalse(r.context["has_selection"])
        self.assertContains(r, "یک نژاد یا زیررده را انتخاب کنید")

    def test_select_breed_shows_all_its_dogs(self):
        r = self.client.get(self.url, {"breed": self.pit.pk})
        self.assertEqual(self.names(r), ["Bully1", "PitNoSub", "Rocky"])
        self.assertTrue([n for n in r.context["tree"] if n["is_open"]][0]["breed"] == self.pit)

    def test_select_variety(self):
        r = self.client.get(self.url, {"breed": self.pit.pk, "variety": self.bully.pk})
        self.assertEqual(self.names(r), ["Bully1"])
        self.assertEqual(r.context["selected_variety"], self.bully)

    def test_variety_none_and_breed_none(self):
        r = self.client.get(self.url, {"breed": self.pit.pk, "variety": "none"})
        self.assertEqual(self.names(r), ["PitNoSub"])
        r = self.client.get(self.url, {"breed": "none"})
        self.assertEqual(self.names(r), ["Nobreed"])

    def test_variety_of_other_breed_is_ignored(self):
        r = self.client.get(self.url, {"breed": self.pit.pk, "variety": self.euro.pk})
        self.assertIsNone(r.context["selected_variety"])
        self.assertEqual(self.names(r), ["Bully1", "PitNoSub", "Rocky"])

    def test_garbage_params_do_not_crash(self):
        for params in ({"breed": "abc"}, {"breed": "9999"}, {"breed": self.pit.pk, "variety": "x"}, {"breed": self.pit.pk, "page": "zzz"}):
            self.assertEqual(self.client.get(self.url, params).status_code, 200)

    def test_search_and_status_filter_inside_selection(self):
        make_dog("Rocket", "M", breed=self.pit, variety=self.apbt, status="sold")
        r = self.client.get(self.url, {"breed": self.pit.pk, "q": "rock"})
        self.assertEqual(self.names(r), ["Rocket", "Rocky"])
        r = self.client.get(self.url, {"breed": self.pit.pk, "q": "rock", "status": "sold"})
        self.assertEqual(self.names(r), ["Rocket"])

    def test_login_required_and_nav_item(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.client.force_login(self.viewer)
        self.assertContains(self.client.get(reverse("core:dashboard")), 'href="/panel/breeds/"')

    def test_dog_detail_links_to_menu(self):
        r = self.client.get(self.d1.get_absolute_url())
        self.assertContains(r, f"/panel/breeds/?breed={self.pit.pk}&variety={self.apbt.pk}")


class SeparateLookupListsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_pedigree", verbosity=0)
        cls.admin = User.objects.create_user("a", password="pw", role="admin")
        cls.pit = Breed.objects.get(name="پیت‌بول")

    def setUp(self):
        self.client.force_login(self.admin)

    def test_index_lists_breeds_and_varieties_separately(self):
        r = self.client.get(reverse("pedigree:lookup_index"))
        titles = [t for _, t, _, _ in r.context["lookups"]]
        self.assertIn("نژادها", titles)
        self.assertIn("زیررده‌ها", titles)

    def test_breed_list_does_not_contain_subtypes(self):
        r = self.client.get(reverse("pedigree:lookup_list", args=["breeds"]))
        names = [b.name for b in r.context["items"]]
        self.assertEqual(names, ["پیت‌بول"])  # APBT، بولی و ... اینجا نیستند
        self.assertEqual(r.context["items"][0].n_varieties, Variety.objects.filter(breed=self.pit).count())

    def test_variety_form_requires_breed_and_is_first_field(self):
        url = reverse("pedigree:lookup_create", args=["varieties"])
        form = self.client.get(url).context["form"]
        self.assertEqual(list(form.fields)[0], "breed")
        r = self.client.post(url, {"name": "بدون نژاد", "sort_order": 0, "is_active": "on"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Variety.objects.filter(name="بدون نژاد").exists())

    def test_add_variety_for_chosen_breed_preselects_and_returns_to_filtered_list(self):
        dob = Breed.objects.create(name="دوبرمن")
        url = reverse("pedigree:lookup_create", args=["varieties"])
        self.assertEqual(self.client.get(url, {"breed": dob.pk}).context["form"].initial["breed"], dob.pk)
        r = self.client.post(url, {"breed": dob.pk, "name": "اروپایی", "sort_order": 0, "is_active": "on"})
        self.assertRedirects(r, reverse("pedigree:lookup_list", args=["varieties"]) + f"?breed={dob.pk}", fetch_redirect_response=False)
        self.assertEqual(Variety.objects.get(name="اروپایی").breed, dob)

    def test_variety_list_filtered_by_breed(self):
        dob = Breed.objects.create(name="دوبرمن")
        Variety.objects.create(breed=dob, name="اروپایی")
        r = self.client.get(reverse("pedigree:lookup_list", args=["varieties"]), {"breed": dob.pk})
        self.assertEqual([v.name for v in r.context["items"]], ["اروپایی"])
        self.assertEqual(r.context["current_breed"], dob)
        r = self.client.get(reverse("pedigree:lookup_list", args=["varieties"]))
        self.assertGreater(len(r.context["items"]), 5)

    def test_variety_list_without_breeds_shows_hint(self):
        Variety.objects.all().delete()
        Breed.objects.all().delete()
        r = self.client.get(reverse("pedigree:lookup_list", args=["varieties"]))
        self.assertContains(r, "اول باید یک")
