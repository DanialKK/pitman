import json
import re
from datetime import timedelta

from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.blog.models import Media, Post, PostFAQ
from apps.core.models import HomeFAQ, KennelSettings
from apps.pedigree.models import Breed, DogMedia, Variety, VarietyFAQ
from apps.pedigree.tests.factories import make_dog
from apps.site import seo

BASE = "https://pitman.ir"
SCRIPT = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)


def ld(response):
    """همهٔ بلوک‌های JSON-LD صفحه → {@type: dict}"""
    html = response.content.decode()
    return {d["@type"]: d for d in (json.loads(raw) for raw in SCRIPT.findall(html))}


@override_settings(PUBLIC_BASE_URL=BASE)
class JsonLdTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ks = KennelSettings.load()
        ks.name, ks.name_en = "پیت من", "Pit Man"
        ks.logo_url = "https://cdn.example.com/logo.png"
        ks.phone, ks.email, ks.address = "0211234567", "a@b.ir", "تهران، خیابان آزمایش"
        ks.instagram, ks.telegram = "https://instagram.com/pitman", "pitman_id"  # دومی لینک نیست
        ks.save()
        HomeFAQ.objects.create(question="سؤال خانه؟", answer="پاسخ خانه", is_active=True)
        HomeFAQ.objects.create(question="مخفی", answer="x", is_active=False)
        cls.breed = Breed.objects.create(name="پیت‌بول")
        cls.variety = Variety.objects.create(breed=cls.breed, name="APBT")
        VarietyFAQ.objects.create(variety=cls.variety, question="سؤال زیررده؟", answer="پاسخ", is_active=True)
        cls.dog = make_dog("Rex", "M", is_public=True, breed=cls.breed, variety=cls.variety)
        DogMedia.objects.create(dog=cls.dog, url="https://x.test/rex.jpg", is_cover=True)
        cover = Media.objects.create(external_url="https://x.test/cover.jpg")
        cls.post = Post.objects.create(
            title="آموزش توله", slug="puppy-guide", excerpt="خلاصه", content="<p>متن</p>", cover=cover,
            status="published", published_at=timezone.now() - timedelta(hours=1),
        )
        PostFAQ.objects.create(post=cls.post, question="سؤال مقاله؟", answer="پاسخ مقاله", is_active=True)

    def test_home_organization_website_faq(self):
        data = ld(self.client.get(reverse("site:home")))
        org = data["Organization"]
        self.assertEqual(org["url"], BASE + "/")
        self.assertEqual((org["name"], org["alternateName"]), ("پیت من", "Pit Man"))
        self.assertEqual(org["logo"], "https://cdn.example.com/logo.png")
        self.assertEqual((org["telephone"], org["email"]), ("0211234567", "a@b.ir"))
        self.assertEqual(org["address"]["streetAddress"], "تهران، خیابان آزمایش")
        self.assertEqual(org["sameAs"], ["https://instagram.com/pitman"])  # آیدی تلگرام لینک معتبر نیست
        self.assertEqual(data["WebSite"]["url"], BASE + "/")
        self.assertEqual([q["name"] for q in data["FAQPage"]["mainEntity"]], ["سؤال خانه؟"])

    def test_org_omits_empty_fields(self):
        ks = KennelSettings.load()
        ks.phone = ks.email = ks.address = ks.instagram = ks.telegram = ""
        ks.save()
        org = ld(self.client.get(reverse("site:home")))["Organization"]
        for key in ("telephone", "email", "address", "sameAs"):
            self.assertNotIn(key, org)

    def test_post_blogposting_breadcrumb_faq(self):
        url = reverse("site:post_detail", args=[self.post.slug])
        data = ld(self.client.get(url))
        post = data["BlogPosting"]
        self.assertEqual(post["headline"], "آموزش توله")
        self.assertEqual(post["image"], "https://x.test/cover.jpg")
        self.assertEqual(post["inLanguage"], "fa-IR")
        self.assertEqual(post["mainEntityOfPage"]["@id"], BASE + url)
        self.assertEqual(post["datePublished"], self.post.published_at.isoformat())
        self.assertIn("dateModified", post)
        self.assertEqual(post["author"]["@type"], "Organization")
        self.assertEqual(post["publisher"]["name"], "پیت من")
        self.assertEqual([i["name"] for i in data["BreadcrumbList"]["itemListElement"]],
                         ["صفحهٔ اصلی", "وبلاگ", "آموزش توله"])
        for item in data["BreadcrumbList"]["itemListElement"]:
            self.assertTrue(item["item"].startswith(BASE + "/"))
        self.assertEqual(data["FAQPage"]["mainEntity"][0]["acceptedAnswer"]["text"], "پاسخ مقاله")

    def test_dog_webpage_and_breadcrumb_without_product(self):
        url = reverse("site:dog_detail", args=[self.dog.slug])
        r = self.client.get(url)
        data = ld(r)
        page = data["WebPage"]
        self.assertEqual(page["url"], BASE + url)
        self.assertEqual(page["primaryImageOfPage"]["@type"], "ImageObject")
        self.assertEqual(page["primaryImageOfPage"]["contentUrl"], "https://x.test/rex.jpg")
        crumbs = data["BreadcrumbList"]["itemListElement"]
        self.assertEqual([c["name"] for c in crumbs], ["صفحهٔ اصلی", "سگ‌ها", "پیت‌بول", "APBT", "Rex"])
        self.assertEqual(crumbs[-1]["item"], BASE + url)
        self.assertEqual(crumbs[2]["item"], BASE + reverse("site:breed_detail", args=[self.breed.slug]))
        self.assertNotIn("Product", data)
        self.assertNotContains(r, '"Offer"')

    def test_dog_without_photo_has_no_image(self):
        dog = make_dog("Bare", "F", is_public=True)
        data = ld(self.client.get(reverse("site:dog_detail", args=[dog.slug])))
        self.assertNotIn("primaryImageOfPage", data["WebPage"])
        self.assertEqual([c["name"] for c in data["BreadcrumbList"]["itemListElement"]], ["صفحهٔ اصلی", "سگ‌ها", "Bare"])

    def test_variety_and_breed_breadcrumbs_and_faq(self):
        url = reverse("site:variety_detail", args=[self.breed.slug, self.variety.slug])
        data = ld(self.client.get(url))
        crumbs = data["BreadcrumbList"]["itemListElement"]
        self.assertEqual([c["name"] for c in crumbs], ["صفحهٔ اصلی", "سگ‌ها", "پیت‌بول", "APBT"])
        self.assertEqual(crumbs[-1]["item"], BASE + url)
        self.assertEqual(data["FAQPage"]["mainEntity"][0]["name"], "سؤال زیررده؟")
        breed = ld(self.client.get(reverse("site:breed_detail", args=[self.breed.slug])))
        self.assertEqual(len(breed["BreadcrumbList"]["itemListElement"]), 3)
        self.assertNotIn("FAQPage", breed)

    def test_json_is_xss_safe(self):
        out = seo.to_script({"name": "</script><script>alert(1)</script> & x"})
        inner = SCRIPT.search(out).group(1)
        self.assertNotIn("<", inner)
        self.assertNotIn(">", inner)
        self.assertNotIn("&", inner)
        self.assertEqual(json.loads(inner)["name"], "</script><script>alert(1)</script> & x")

    def test_persian_is_not_ascii_escaped(self):
        r = self.client.get(reverse("site:home"))
        self.assertIn('"name":"پیت من"', r.content.decode())

    def test_functions_return_plain_dicts_without_request_context(self):
        req = RequestFactory().get("/")
        self.assertEqual(seo.organization(KennelSettings.load(), req)["@type"], "Organization")
        self.assertIsNone(seo.faq_page([]))
