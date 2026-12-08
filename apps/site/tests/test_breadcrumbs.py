import json
import re

from django.test import TestCase, override_settings
from django.urls import reverse

from apps.pedigree.models import Breed, Variety
from apps.pedigree.tests.factories import make_dog

BASE = "https://pitman.ir"
NAV = re.compile(r'<nav[^>]*data-breadcrumbs[^>]*>(.*?)</nav>', re.S)
LINK = re.compile(r'<a href="([^"]+)"')
LD = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)


def visible(response):
    html = response.content.decode()
    navs = NAV.findall(html)
    assert len(navs) == 1, "exactly one shared breadcrumb nav expected"
    return navs[0], LINK.findall(navs[0])


@override_settings(PUBLIC_BASE_URL=BASE)
class BreadcrumbTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.breed = Breed.objects.create(name="نژاد", slug="pit-bull")
        cls.variety = Variety.objects.create(breed=cls.breed, name="زیر", slug="apbt")
        cls.dog = make_dog("Rex", "M", is_public=True, breed=cls.breed, variety=cls.variety, slug="rex")
        cls.bare = make_dog("Bare", "F", is_public=True, slug="bare")
        cls.nov = make_dog("NoVar", "F", is_public=True, breed=cls.breed, slug="novar")

    def test_all_levels_and_last_item_is_not_a_link(self):
        cases = {
            "/dogs/": ["/"],
            "/dogs/pit-bull/": ["/", "/dogs/"],
            "/dogs/pit-bull/apbt/": ["/", "/dogs/", "/dogs/pit-bull/"],
            "/dogs/dog/rex/": ["/", "/dogs/", "/dogs/pit-bull/", "/dogs/pit-bull/apbt/"],
        }
        for url, links in cases.items():
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
            nav, hrefs = visible(r)
            self.assertEqual(hrefs, links, url)
            self.assertIn('aria-current="page"', nav)

    def test_dog_list_has_home_link_and_current_dogs(self):
        _, hrefs = visible(self.client.get("/dogs/"))
        self.assertEqual(hrefs, ["/"])

    def test_missing_levels_are_omitted(self):
        _, hrefs = visible(self.client.get("/dogs/dog/bare/"))
        self.assertEqual(hrefs, ["/", "/dogs/"])
        _, hrefs = visible(self.client.get("/dogs/dog/novar/"))
        self.assertEqual(hrefs, ["/", "/dogs/", "/dogs/pit-bull/"])

    def test_jsonld_matches_visible_trail(self):
        for url in ("/dogs/pit-bull/", "/dogs/pit-bull/apbt/", "/dogs/dog/rex/", "/dogs/dog/bare/", "/dogs/dog/novar/"):
            r = self.client.get(url)
            _, hrefs = visible(r)
            html = r.content.decode()
            data = [json.loads(x) for x in LD.findall(html)]
            items = next(d for d in data if d["@type"] == "BreadcrumbList")["itemListElement"]
            self.assertEqual([i["item"] for i in items][:-1], [BASE + h for h in hrefs], url)
            self.assertEqual(items[-1]["item"], BASE + url)
            self.assertEqual(items[0]["name"], "صفحهٔ اصلی")
            self.assertEqual(items[1]["name"], "سگ‌ها")

    def test_old_prefix_is_gone_and_reserved_slug_still_works(self):
        self.assertEqual(self.client.get("/our-dogs/").status_code, 404)
        self.assertEqual(reverse("site:dog_detail", args=["rex"]), "/dogs/dog/rex/")
