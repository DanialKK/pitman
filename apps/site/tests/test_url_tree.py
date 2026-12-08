from django.test import TestCase
from django.urls import resolve, reverse

from apps.pedigree.models import Breed, Variety
from apps.pedigree.tests.factories import make_dog


class UrlTreeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.breed = Breed.objects.create(name="نژاد", slug="pit-bull")
        cls.variety = Variety.objects.create(breed=cls.breed, name="زیر", slug="apbt")
        cls.dog = make_dog("Rex", "M", is_public=True, breed=cls.breed, variety=cls.variety, slug="rex")
        cls.hidden = make_dog("Hid", "M", is_public=False, breed=cls.breed, variety=cls.variety, slug="hid")

    def test_reverse(self):
        self.assertEqual(reverse("site:dog_list"), "/dogs/")
        self.assertEqual(reverse("site:dog_detail", args=["rex"]), "/dogs/dog/rex/")
        self.assertEqual(reverse("site:breed_detail", args=["pit-bull"]), "/dogs/pit-bull/")
        self.assertEqual(reverse("site:variety_detail", args=["pit-bull", "apbt"]), "/dogs/pit-bull/apbt/")
        self.assertEqual(reverse("site:track_detail", args=["ABCD2345"]), "/track/ABCD2345/")

    def test_resolve(self):
        for path, name, kwargs in [
            ("/dogs/", "dog_list", {}),
            ("/dogs/dog/rex/", "dog_detail", {"slug": "rex"}),
            ("/dogs/pit-bull/", "breed_detail", {"slug": "pit-bull"}),
            ("/dogs/pit-bull/apbt/", "variety_detail", {"breed_slug": "pit-bull", "slug": "apbt"}),
        ]:
            m = resolve(path)
            self.assertEqual((m.namespace, m.url_name, m.kwargs), ("site", name, kwargs), path)

    def test_pages_render(self):
        for url in ("/dogs/", "/dogs/dog/rex/", "/dogs/pit-bull/", "/dogs/pit-bull/apbt/"):
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_non_public_dog_is_404(self):
        self.assertEqual(self.client.get("/dogs/dog/hid/").status_code, 404)

    def test_old_routes_are_gone(self):
        for url in (f"/breeds/{self.breed.slug}/", f"/breeds/{self.breed.pk}/", f"/breeds/{self.breed.slug}/apbt/",
                    f"/breeds/{self.breed.pk}/varieties/{self.variety.pk}/", "/dog/rex/", f"/dog/{self.dog.pk}/"):
            self.assertEqual(self.client.get(url).status_code, 404, url)

    def test_panel_routes_stay_in_the_panel(self):
        self.assertEqual(resolve("/panel/dogs/").namespace, "pedigree")
        self.assertEqual(resolve("/panel/breeds/").namespace, "pedigree")
        self.assertEqual(resolve("/panel/breeds/").url_name, "breed_browse")
        for url in ("/panel/dogs/", "/panel/breeds/"):  # بدون ورود به صفحهٔ ورود می‌رود، نه ۴۰۴
            r = self.client.get(url)
            self.assertEqual(r.status_code, 302, url)
            self.assertIn("/panel/login/", r["Location"])

    def test_reserved_breed_slug_does_not_shadow_dog_pages(self):
        self.assertEqual(self.client.get("/dogs/dog/rex/").status_code, 200)

    def test_sitemap_lists_dog_list_and_new_dog_urls(self):
        xml = self.client.get(reverse("sitemap")).content.decode()
        self.assertIn("/dogs/</loc>", xml)
        self.assertIn("/dogs/dog/rex/</loc>", xml)
        self.assertIn("/dogs/pit-bull/apbt/</loc>", xml)
        self.assertNotIn("/dogs/dog/hid/", xml)
