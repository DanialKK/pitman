import re
from datetime import date, datetime, timezone as dt_tz

from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.blog.models import Post
from apps.core.templatetags.core_tags import jalali
from apps.pedigree.models import Breed, Variety
from apps.pedigree.tests.factories import make_dog


class JalaliFilterTests(SimpleTestCase):
    def test_date(self):
        self.assertEqual(jalali(date(2026, 3, 21)), "1405/01/01")

    def test_aware_datetime_uses_local_timezone(self):
        # 2026-03-20 22:00 UTC = 2026-03-21 01:30 Tehran -> 1 Farvardin 1405
        self.assertEqual(jalali(datetime(2026, 3, 20, 22, 0, tzinfo=dt_tz.utc)), "1405/01/01")

    def test_long_format_has_persian_month_name(self):
        self.assertEqual(jalali(date(2026, 3, 21), "long"), "1 فروردین 1405")

    def test_empty(self):
        self.assertEqual(jalali(None), "—")


class NoGregorianDatesOnPublicPagesTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_pages_show_jalali_only(self):
        breed = Breed.objects.create(name="نژاد")
        variety = Variety.objects.create(breed=breed, name="زیر")
        dog = make_dog("Rex", "M", is_public=True, breed=breed, variety=variety, birth_date=date(2023, 3, 5))
        when = datetime(2026, 3, 20, 22, 0, tzinfo=dt_tz.utc)
        post = Post.objects.create(title="نوشته", slug="p-one", status="published", published_at=when)
        pages = {
            "dog": (reverse("site:dog_detail", args=[dog.slug]), ["2023/03/05", "2023-03-05", "March 5"], "۱۴۰۱/۱۲/۱۴"),
            "post": (reverse("site:post_detail", args=[post.slug]), ["2026/03/2", "2026-03-2", "March 2"], "۱۴۰۵/۰۱/۰۱"),
            "list": (reverse("site:blog_list"), ["2026/03/2", "2026-03-2", "March 2"], "۱۴۰۵/۰۱/۰۱"),
        }
        for name, (url, gregorian, persian) in pages.items():
            html = re.sub(r"<script.*?</script>", "", self.client.get(url).content.decode(), flags=re.S)  # JSON-LD keeps ISO dates
            self.assertIn(persian, html, name)
            for g in gregorian:
                self.assertNotIn(g, html, f"{name}: {g}")
