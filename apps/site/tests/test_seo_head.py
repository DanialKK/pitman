from datetime import timedelta

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.blog.models import Category, Post
from apps.core.models import KennelSettings
from apps.pedigree.models import Breed, Variety
from apps.pedigree.tests.factories import make_dog

BASE = "https://pitman.ir"


@override_settings(PUBLIC_BASE_URL=BASE)
class SeoHeadTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ks = KennelSettings.load()
        ks.short_description = "پرورش حرفه‌ای سگ"
        ks.logo_url = "https://cdn.example.com/logo.png"
        ks.save()
        cls.cat = Category.objects.create(
            name="آموزش", slug="training", meta_title="عنوان سئو دسته", meta_description="توضیح سئو دسته",
        )
        cls.post = Post.objects.create(
            title="آموزش توله", slug="puppy-guide", excerpt="خلاصهٔ مقاله", content="<p>متن</p>",
            meta_description="توضیح سئوی مقاله", status="published",
            published_at=timezone.now() - timedelta(hours=1),
        )
        cls.post.categories.add(cls.cat)
        cls.breed = Breed.objects.create(name="پیت‌بول", description="توضیح نژاد")
        cls.variety = Variety.objects.create(breed=cls.breed, name="APBT", description="توضیح زیررده")
        cls.dog = make_dog("Rex", "M", is_public=True, breed=cls.breed, variety=cls.variety)

    def test_post_page(self):
        r = self.client.get(reverse("site:post_detail", args=[self.post.slug]) + "?utm=x")
        url = BASE + reverse("site:post_detail", args=[self.post.slug])
        self.assertContains(r, f'<link rel="canonical" href="{url}">')
        self.assertContains(r, '<meta property="og:title" content="آموزش توله — ')
        self.assertContains(r, '<meta property="og:type" content="article">')
        self.assertContains(r, '<meta name="description" content="توضیح سئوی مقاله">')
        self.assertContains(r, '<meta property="og:locale" content="fa_IR">')
        self.assertContains(r, '<meta property="og:image" content="https://cdn.example.com/logo.png">')
        self.assertNotContains(r, 'name="robots"')

    def test_blog_search_is_noindex_with_clean_canonical(self):
        r = self.client.get(reverse("site:blog_list"), {"q": "توله"})
        self.assertContains(r, f'<link rel="canonical" href="{BASE}/articles/">')
        self.assertContains(r, '<meta name="robots" content="noindex,follow">')
        self.assertContains(r, '<meta property="og:title" content="وبلاگ — ')

    def test_category_query_param_canonicalizes_to_category_url(self):
        r = self.client.get(reverse("site:blog_list"), {"category": "training"})
        self.assertContains(r, f'<link rel="canonical" href="{BASE}/articles/category/training/">')
        self.assertContains(r, '<meta name="description" content="توضیح سئو دسته">')
        self.assertContains(r, '<meta property="og:title" content="عنوان سئو دسته — ')
        self.assertNotContains(r, 'name="robots"')

    def test_canonical_keeps_page_number_only(self):
        for i in range(13):
            p = Post.objects.create(
                title=f"نوشته {i}", slug=f"p{i}", status="published",
                published_at=timezone.now() - timedelta(minutes=i + 2),
            )
            p.categories.add(self.cat)
        r = self.client.get(reverse("site:blog_list"), {"page": 2, "category": "training"})
        self.assertContains(r, f'<link rel="canonical" href="{BASE}/articles/category/training/?page=2">')
        r = self.client.get(reverse("site:blog_list"), {"page": 1})
        self.assertContains(r, f'<link rel="canonical" href="{BASE}/articles/">')

    def test_dog_page(self):
        r = self.client.get(reverse("site:dog_detail", args=[self.dog.slug]))
        self.assertContains(r, f'<link rel="canonical" href="{BASE}/our-dogs/dog/{self.dog.slug}/">')
        self.assertContains(r, '<meta property="og:title" content="Rex — ')
        self.assertContains(r, "Rex — نر، نژاد پیت‌بول (APBT)")
        self.assertNotContains(r, 'name="robots"')

    def test_track_pages_are_noindex(self):
        r = self.client.get(reverse("site:track"))
        self.assertContains(r, '<meta name="robots" content="noindex,follow">')
        r = self.client.get(reverse("site:track_detail", args=["ZZZZ-ZZZZ"]))
        self.assertContains(r, '<meta name="robots" content="noindex,follow">', status_code=404)

    def test_home_title_breed_and_variety_descriptions(self):
        r = self.client.get(reverse("site:home"))
        self.assertContains(r, "<title>پیت من - پرورش حرفه‌ای سگ</title>")
        self.assertContains(r, f'<link rel="canonical" href="{BASE}/">')
        self.assertContains(r, '<link rel="icon" href="https://cdn.example.com/logo.png">')
        self.assertContains(r, '<meta name="theme-color"')
        r = self.client.get(reverse("site:breed_detail", args=[self.breed.slug]))
        self.assertContains(r, '<meta name="description" content="توضیح نژاد">')
        r = self.client.get(reverse("site:variety_detail", args=[self.breed.slug, self.variety.slug]))
        self.assertContains(r, '<meta name="description" content="توضیح زیررده">')

    @override_settings(PUBLIC_BASE_URL="")
    def test_canonical_falls_back_to_request_host(self):
        r = self.client.get(reverse("site:rules"))
        self.assertContains(r, '<link rel="canonical" href="http://testserver/rules/">')

    def test_description_is_truncated_and_plain(self):
        self.breed.description = "<b>x</b> " + "کلمه " * 80
        self.breed.save()
        r = self.client.get(reverse("site:breed_detail", args=[self.breed.slug]))
        import re
        desc = re.search(r'<meta name="description" content="([^"]*)"', r.content.decode()).group(1)
        self.assertLessEqual(len(desc), 160)
        self.assertNotIn("<b>", desc)


@override_settings(PUBLIC_BASE_URL=BASE)
class SeoFieldsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.breed = Breed.objects.create(name="دوبرمن", name_en="Doberman", description="توضیح نژاد")
        cls.variety = Variety.objects.create(breed=cls.breed, name="اروپایی", name_en="European", description="توضیح زیررده")
        cls.dog = make_dog("Rex", "M", is_public=True, breed=cls.breed, variety=cls.variety)

    def test_breed_fields_used_and_fallback(self):
        url = reverse("site:breed_detail", args=[self.breed.slug])
        r = self.client.get(url)  # fallback: name_en در عنوان و توضیح
        self.assertContains(r, "<title>دوبرمن (Doberman) — ")
        self.assertContains(r, '<meta name="description" content="دوبرمن (Doberman): توضیح نژاد">')
        self.breed.meta_title, self.breed.meta_description = "عنوان سفارشی نژاد", "توضیح سفارشی نژاد"
        self.breed.save()
        r = self.client.get(url)
        self.assertContains(r, "<title>عنوان سفارشی نژاد — ")
        self.assertContains(r, '<meta property="og:title" content="عنوان سفارشی نژاد — ')
        self.assertContains(r, '<meta name="description" content="توضیح سفارشی نژاد">')

    def test_variety_fields_used_and_fallback(self):
        url = reverse("site:variety_detail", args=[self.breed.slug, self.variety.slug])
        r = self.client.get(url)
        self.assertContains(r, "<title>اروپایی (European) — دوبرمن — ")
        self.assertContains(r, '<meta name="description" content="اروپایی (European): توضیح زیررده">')
        self.variety.meta_title, self.variety.meta_description = "عنوان زیررده", "توضیح سفارشی زیررده"
        self.variety.save()
        r = self.client.get(url)
        self.assertContains(r, "<title>عنوان زیررده — ")
        self.assertContains(r, '<meta name="description" content="توضیح سفارشی زیررده">')

    def test_no_name_en_keeps_plain_title(self):
        self.breed.name_en = ""
        self.breed.save()
        r = self.client.get(reverse("site:breed_detail", args=[self.breed.slug]))
        self.assertContains(r, "<title>دوبرمن — ")
        self.assertContains(r, '<meta name="description" content="توضیح نژاد">')

    def test_dog_meta_description_and_fallback(self):
        url = reverse("site:dog_detail", args=[self.dog.slug])
        self.assertContains(self.client.get(url), "Rex — نر، نژاد دوبرمن (اروپایی)")
        self.dog.meta_description = "توضیح سفارشی سگ"
        self.dog.save()
        r = self.client.get(url)
        self.assertContains(r, '<meta name="description" content="توضیح سفارشی سگ">')
        self.assertNotContains(r, "Rex — نر، نژاد")

    def test_panel_forms_expose_seo_fields(self):
        from apps.accounts.models import User
        admin = User.objects.create_user(username="adm", password="x", role="admin")
        self.client.force_login(admin)
        r = self.client.get(reverse("pedigree:lookup_update", args=["breeds", self.breed.pk]))
        self.assertContains(r, 'name="meta_title"')
        self.assertContains(r, "<summary")
        r = self.client.get(reverse("pedigree:lookup_update", args=["varieties", self.variety.pk]))
        self.assertContains(r, 'name="meta_description"')
        r = self.client.get(reverse("pedigree:dog_update", args=[self.dog.pk]))
        self.assertContains(r, 'name="meta_description"')
        r = self.client.post(reverse("pedigree:lookup_update", args=["breeds", self.breed.pk]), {
            "name": "دوبرمن", "name_en": "Doberman", "sort_order": 0, "is_active": "on",
            "meta_title": "سئو", "meta_description": "توضیح",
        })
        self.breed.refresh_from_db()
        self.assertEqual((self.breed.meta_title, self.breed.meta_description), ("سئو", "توضیح"))
