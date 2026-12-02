import time
from datetime import timedelta

from django.core import signing
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.blog.models import Category, Post, PostFAQ, PostSlugHistory
from apps.comments.models import Comment
from apps.comments.spam import TOKEN_SALT
from apps.contact.models import ContactMessage
from apps.core.models import HomeCard, HomeCounter, HomeFAQ, KennelSettings
from apps.pedigree.models import Breed, Dog, Variety, VarietyFAQ
from apps.pedigree.tests.factories import make_dog
from apps.site.views import ContactView


class PublicHomeAndMenuTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.pit = Breed.objects.create(name="پیت‌بول", description="توضیح نژاد پیت‌بول", sort_order=0)
        cls.inactive_breed = Breed.objects.create(name="نژاد غیرفعال", is_active=False)
        cls.apbt = Variety.objects.create(breed=cls.pit, name="APBT", description="توضیح APBT", sort_order=0)
        cls.inactive_var = Variety.objects.create(breed=cls.pit, name="زیررده غیرفعال", is_active=False)
        cls.cat = Category.objects.create(name="تغذیه")

    def test_home_renders_settings_counters_cards_faqs_and_menu(self):
        ks = KennelSettings.load()
        ks.short_description = "معرفی کوتاه"
        ks.full_description = "متن کامل درباره ما"
        ks.save()
        HomeCounter.objects.create(title="سگ‌ها", number=50, suffix="+", is_active=True)
        HomeCard.objects.create(title="مشاوره", text="متن کارت", is_active=True)
        HomeFAQ.objects.create(question="سؤال فعال؟", answer="پاسخ <b>امن</b>", sort_order=1, is_active=True)
        HomeFAQ.objects.create(question="سؤال مخفی؟", answer="مخفی", sort_order=2, is_active=False)

        r = self.client.get(reverse("site:home"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "معرفی کوتاه")
        self.assertContains(r, "سگ‌ها")
        self.assertContains(r, "مشاوره")
        self.assertContains(r, "سؤال فعال؟")
        self.assertContains(r, "پاسخ &lt;b&gt;امن&lt;/b&gt;")
        self.assertNotContains(r, "سؤال مخفی؟")

        # Hamburger menu items & self-hosted static JS (no external CDNs)
        self.assertContains(r, "پیت‌بول")
        self.assertContains(r, "APBT")
        self.assertNotContains(r, "نژاد غیرفعال")
        self.assertNotContains(r, "زیررده غیرفعال")
        self.assertContains(r, "تغذیه")
        self.assertContains(r, reverse("site:about"))
        self.assertContains(r, reverse("site:contact"))
        self.assertContains(r, "vendor/alpinejs/alpine.min.js")
        self.assertContains(r, "vendor/htmx/htmx.min.js")
        self.assertNotContains(r, "cdn.jsdelivr.net")
        self.assertNotContains(r, "unpkg.com")


class PublicBreedAndDogTests(TestCase):
    def setUp(self):
        cache.clear()

    @classmethod
    def setUpTestData(cls):
        cls.pit = Breed.objects.create(name="پیت‌بول", description="توضیح نژاد")
        cls.inactive_breed = Breed.objects.create(name="نژاد خاموش", is_active=False)
        cls.apbt = Variety.objects.create(breed=cls.pit, name="APBT", description="توضیح زیررده")
        cls.inactive_var = Variety.objects.create(breed=cls.pit, name="زیررده خاموش", is_active=False)

        cls.breeder = make_dog("Rocky", "M", breed=cls.pit, variety=cls.apbt, role="breeder_ready", is_public=True)
        cls.sale_breeder = make_dog(
            "Bella", "F", breed=cls.pit, variety=cls.apbt, role="breeder_resting",
            for_sale=True, contact_button_enabled=True, is_public=True,
        )
        cls.puppy = make_dog(
            "Pup", "M", breed=cls.pit, variety=cls.apbt, role="puppy_for_sale",
            contact_button_enabled=True, is_public=True, sire=cls.breeder,
        )
        cls.hidden = make_dog("Hidden", "M", breed=cls.pit, variety=cls.apbt, role="breeder_ready", is_public=False)

        VarietyFAQ.objects.create(variety=cls.apbt, question="سؤال زیررده؟", answer="پاسخ زیررده", is_active=True)
        VarietyFAQ.objects.create(variety=cls.apbt, question="سؤال پنهان", answer="خ", is_active=False)

    def test_breed_detail_shows_only_public_dogs(self):
        r = self.client.get(reverse("site:breed_detail", args=[self.pit.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Rocky")
        self.assertNotContains(r, "Hidden")
        self.assertEqual(self.client.get(reverse("site:breed_detail", args=[self.inactive_breed.pk])).status_code, 404)

    def test_variety_detail_splits_breeders_and_puppies_and_shows_badges_and_faqs(self):
        r = self.client.get(reverse("site:variety_detail", args=[self.pit.pk, self.apbt.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertEqual({d.pk for d in r.context["breeders"]}, {self.breeder.pk, self.sale_breeder.pk})
        self.assertEqual([d.pk for d in r.context["puppies"]], [self.puppy.pk])
        self.assertContains(r, "برای فروش - مولد")
        self.assertContains(r, "برای فروش")
        self.assertContains(r, "مولد")
        self.assertContains(r, "توضیح نژاد")
        self.assertContains(r, "توضیح زیررده")
        self.assertContains(r, "سؤال زیررده؟")
        self.assertNotContains(r, "سؤال پنهان")
        self.assertNotContains(r, "Hidden")

    def test_variety_detail_404_for_inactive_or_mismatched_breed(self):
        other = Breed.objects.create(name="دوبرمن")
        self.assertEqual(self.client.get(reverse("site:variety_detail", args=[other.pk, self.apbt.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("site:variety_detail", args=[self.pit.pk, self.inactive_var.pk])).status_code, 404)

    def test_public_dog_detail_and_privacy(self):
        Comment.objects.create(target=self.puppy, name="کاربر", body="نظر تأییدشده", status="approved")
        Comment.objects.create(target=self.puppy, name="کاربر۲", body="نظر در انتظار", status="pending")

        r = self.client.get(reverse("site:dog_detail", args=[self.puppy.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Pup")
        self.assertContains(r, "تماس برای این سگ")
        self.assertContains(r, "نظر تأییدشده")
        self.assertNotContains(r, "نظر در انتظار")

        # Breeder without contact button enabled shouldn't show contact CTA
        r_breeder = self.client.get(reverse("site:dog_detail", args=[self.breeder.pk]))
        self.assertEqual(r_breeder.status_code, 200)
        self.assertNotContains(r_breeder, "تماس برای این سگ")

        # Non-public dog returns 404
        self.assertEqual(self.client.get(reverse("site:dog_detail", args=[self.hidden.pk])).status_code, 404)

    def test_dog_detail_renders_comments_block_and_submits_pending(self):
        dog_url = reverse("site:dog_detail", args=[self.puppy.pk])
        r = self.client.get(dog_url)
        self.assertEqual(r.status_code, 200)
        submit_url = reverse("comments:submit", args=["dog", self.puppy.pk])
        self.assertContains(r, f'action="{submit_url}"')
        self.assertContains(r, 'name="token"')
        self.assertContains(r, 'name="website"')
        self.assertContains(r, f'name="next" value="{dog_url}"')

        aged_token = signing.dumps(time.time() - 10, salt=TOKEN_SALT)
        r_post = self.client.post(
            submit_url,
            {
                "name": "بازدیدکننده",
                "phone": "09120001122",
                "email": "",
                "body": "تولهٔ بسیار زیبایی است",
                "website": "",
                "token": aged_token,
                "next": dog_url,
            },
        )
        self.assertRedirects(r_post, f"{dog_url}#comments", fetch_redirect_response=False)
        c = Comment.objects.get(name="بازدیدکننده")
        self.assertEqual(c.status, Comment.Status.PENDING)
        self.assertEqual(c.target, self.puppy)


class PublicBlogTests(TestCase):
    def setUp(self):
        cache.clear()

    @classmethod
    def setUpTestData(cls):
        cls.cat = Category.objects.create(name="آموزش", slug="training")
        cls.other_cat = Category.objects.create(name="سلامت", slug="health")
        cls.live = Post.objects.create(
            title="آموزش توله",
            slug="آموزش-توله",
            excerpt="خلاصه زنده",
            content="<p>متن زنده</p>",
            status="published",
            published_at=timezone.now() - timedelta(hours=1),
        )
        cls.live.categories.add(cls.cat)
        cls.draft = Post.objects.create(title="پیش‌نویس مخفی", slug="draft-post", status="draft")
        cls.draft.categories.add(cls.cat)
        cls.scheduled = Post.objects.create(
            title="نوشته آینده",
            slug="future-post",
            status="published",
            published_at=timezone.now() + timedelta(days=2),
        )
        PostSlugHistory.objects.create(post=cls.live, slug="old-puppy-guide")
        PostFAQ.objects.create(post=cls.live, question="سؤال مقاله؟", answer="پاسخ مقاله", is_active=True)
        PostFAQ.objects.create(post=cls.live, question="سؤال مخفی مقاله", answer="خ", is_active=False)

    def test_blog_list_and_category_filter_only_show_live_posts(self):
        r = self.client.get(reverse("site:blog_list"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "آموزش توله")
        self.assertNotContains(r, "پیش‌نویس مخفی")
        self.assertNotContains(r, "نوشته آینده")

        r_cat = self.client.get(reverse("site:blog_category", args=[self.cat.slug]))
        self.assertEqual(r_cat.status_code, 200)
        self.assertContains(r_cat, "آموزش توله")

        r_empty = self.client.get(reverse("site:blog_category", args=[self.other_cat.slug]))
        self.assertEqual(r_empty.status_code, 200)
        self.assertNotContains(r_empty, "آموزش توله")

        self.assertEqual(self.client.get(reverse("site:blog_category", args=["non-existent"])).status_code, 404)

    def test_post_detail_persian_slug_and_old_slug_redirect(self):
        r = self.client.get(reverse("site:post_detail", args=[self.live.slug]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "متن زنده")
        self.assertContains(r, "سؤال مقاله؟")
        self.assertNotContains(r, "سؤال مخفی مقاله")

        r_old = self.client.get(reverse("site:post_detail", args=["old-puppy-guide"]))
        self.assertRedirects(r_old, reverse("site:post_detail", args=[self.live.slug]), status_code=301, fetch_redirect_response=False)

        self.assertEqual(self.client.get(reverse("site:post_detail", args=[self.draft.slug])).status_code, 404)
        self.assertEqual(self.client.get(reverse("site:post_detail", args=[self.scheduled.slug])).status_code, 404)

    def test_menu_blog_posts_partial(self):
        r = self.client.get(reverse("site:menu_blog_posts"), {"category": self.cat.slug})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "آموزش توله")
        self.assertNotContains(r, "پیش‌نویس مخفی")

    def test_post_detail_renders_comments_block_and_submits_pending(self):
        post_url = reverse("site:post_detail", args=[self.live.slug])
        r = self.client.get(post_url)
        self.assertEqual(r.status_code, 200)
        submit_url = reverse("comments:submit", args=["post", self.live.pk])
        self.assertContains(r, f'action="{submit_url}"')
        self.assertContains(r, 'name="token"')
        self.assertContains(r, 'name="website"')
        self.assertContains(r, f'name="next" value="/articles/{self.live.slug}/"')

        aged_token = signing.dumps(time.time() - 10, salt=TOKEN_SALT)
        r_post = self.client.post(
            submit_url,
            {
                "name": "خواننده",
                "phone": "",
                "email": "reader@example.com",
                "body": "مطلب بسیار مفیدی بود، ممنون",
                "website": "",
                "token": aged_token,
                "next": post_url,
            },
        )
        self.assertRedirects(r_post, f"{post_url}#comments", fetch_redirect_response=False)
        c = Comment.objects.get(name="خواننده")
        self.assertEqual(c.status, Comment.Status.PENDING)
        self.assertEqual(c.target, self.live)

        # Unsafe external next URL falls back to target.get_absolute_url()
        r_unsafe = self.client.post(
            submit_url,
            {
                "name": "کاربر",
                "phone": "",
                "email": "",
                "body": "نظر با مسیر نامعتبر",
                "website": "",
                "token": signing.dumps(time.time() - 10, salt=TOKEN_SALT),
                "next": "https://evil.test/phish",
            },
            REMOTE_ADDR="9.9.9.9",
        )
        self.assertRedirects(
            r_unsafe,
            f"{self.live.get_absolute_url()}#comments",
            fetch_redirect_response=False,
        )


class PublicAboutAndContactTests(TestCase):
    def setUp(self):
        cache.clear()

    @classmethod
    def setUpTestData(cls):
        cls.sale_dog = make_dog(
            "SaleDog", "M", role="puppy_for_sale", contact_button_enabled=True, is_public=True,
        )

    def _valid_token(self):
        return signing.dumps(time.time() - 10, salt=TOKEN_SALT)

    def test_about_page(self):
        ks = KennelSettings.load()
        ks.about_title = "داستان پیت من"
        ks.full_description = "معرفی کامل مجموعه"
        ks.save()
        r = self.client.get(reverse("site:about"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "داستان پیت من")
        self.assertContains(r, "معرفی کامل مجموعه")

    def test_contact_page_submit_and_dog_inquiry(self):
        r = self.client.get(reverse("site:contact") + f"?dog={self.sale_dog.pk}")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "SaleDog")

        # Valid submission with aged token
        r_post = self.client.post(
            reverse("site:contact"),
            {
                "name": "علی رضایی",
                "phone": "09120000000",
                "email": "",
                "subject": "استعلام",
                "message": "سلام وقت بخیر",
                "dog": self.sale_dog.pk,
                "token": self._valid_token(),
            },
        )
        self.assertRedirects(r_post, reverse("site:contact"), fetch_redirect_response=False)
        msg = ContactMessage.objects.get()
        self.assertEqual(msg.name, "علی رضایی")
        self.assertEqual(msg.dog, self.sale_dog)
        self.assertEqual(msg.source, ContactMessage.Source.DOG_BUTTON)

    def test_contact_honeypot_and_fast_token(self):
        # Fast token rejected
        fast_token = signing.dumps(time.time(), salt=TOKEN_SALT)
        r_fast = self.client.post(
            reverse("site:contact"),
            {"name": "سارا", "phone": "0912", "message": "سلام", "token": fast_token},
        )
        self.assertEqual(r_fast.status_code, 200)
        self.assertFalse(ContactMessage.objects.exists())

        # Honeypot filled: silently ignored
        r_bot = self.client.post(
            reverse("site:contact"),
            {"name": "ربات", "phone": "0912", "message": "سلام", "website": "http://spam.test", "token": self._valid_token()},
        )
        self.assertRedirects(r_bot, reverse("site:contact"), fetch_redirect_response=False)
        self.assertFalse(ContactMessage.objects.exists())

    def test_contact_rate_limit_per_ip(self):
        url = reverse("site:contact")
        for i in range(3):
            r = self.client.post(
                url,
                {
                    "name": f"کاربر {i}",
                    "phone": "09120000000",
                    "message": f"پیام شماره {i}",
                    "token": self._valid_token(),
                },
            )
            self.assertEqual(r.status_code, 302)
        self.assertEqual(ContactMessage.objects.count(), 3)

        # 4th message from same IP is blocked with Persian message
        r_limited = self.client.post(
            url,
            {
                "name": "کاربر ۴",
                "phone": "09120000000",
                "message": "پیام چهارم",
                "token": self._valid_token(),
            },
        )
        self.assertEqual(r_limited.status_code, 200)
        self.assertContains(r_limited, ContactView.RATE_MESSAGE)
        self.assertEqual(ContactMessage.objects.count(), 3)

        # Different IP can still submit
        r_other_ip = self.client.post(
            url,
            {
                "name": "کاربر دیگر",
                "phone": "09121111111",
                "message": "پیام از آی‌پی دیگر",
                "token": self._valid_token(),
            },
            REMOTE_ADDR="5.6.7.8",
        )
        self.assertEqual(r_other_ip.status_code, 302)
        self.assertEqual(ContactMessage.objects.count(), 4)
