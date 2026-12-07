import re

from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.core.models import KennelSettings

PAGES = ("site:home", "site:contact", "site:rules", "site:track", "site:dog_list", "site:blog_list")


def header_html(response):
    html = response.content.decode()
    return re.search(r"<header.*?</header>", html, re.S).group(0)


def quick_nav(header):
    return re.search(r'<nav[^>]*aria-label="دسترسی سریع".*?</nav>', header, re.S).group(0)


class TopBarTests(TestCase):
    def set_phone(self, phone):
        ks = KennelSettings.load()
        ks.phone = phone
        ks.save()

    def test_three_quick_links_with_icons_and_aria_labels(self):
        self.set_phone("0912 000 0000")
        nav = quick_nav(header_html(self.client.get(reverse("site:home"))))
        self.assertIn(f'href="{reverse("site:track")}"', nav)
        self.assertIn(f'href="{reverse("site:contact")}"', nav)
        self.assertIn('href="tel:0912 000 0000"', nav)
        for label in ("استعلام اصالت", "تماس با ما", "تماس تلفنی"):
            self.assertIn(f'aria-label="{label}"', nav)
            self.assertIn(f'<span class="qa-label">{label}</span>', nav)
        self.assertEqual(nav.count("<svg"), 3)
        self.assertEqual(nav.count("inline-flex h-11 shrink-0"), 3)

    def test_phone_link_only_when_phone_is_set(self):
        self.set_phone("")
        nav = quick_nav(header_html(self.client.get(reverse("site:home"))))
        self.assertNotIn("tel:", nav)
        self.assertNotIn("تماس تلفنی", nav)
        self.assertEqual(nav.count("<a "), 2)

    def test_no_login_or_panel_link_in_header_for_anyone(self):
        self.set_phone("021")
        for logged_in in (False, True):
            if logged_in:
                self.client.force_login(User.objects.create_user("u", password="pw", role="admin"))
            for name in PAGES:
                header = header_html(self.client.get(reverse(name)))
                for forbidden in (reverse("accounts:login"), reverse("core:dashboard"), "ورود به پنل", ">ورود<",
                                  'aria-label="حساب کاربری"'):
                    self.assertNotIn(forbidden, header, f"{name} {logged_in}")

    def test_name_side_can_shrink_so_nothing_overflows(self):
        header = header_html(self.client.get(reverse("site:home")))
        self.assertIn('class="flex min-w-0 items-center gap-3"', header)
        self.assertIn("min-w-0 truncate", header)
        self.assertIn(".qa-label{display:none}", header)  # برچسب‌ها روی موبایل مخفی‌اند (استایل درون‌صفحه)
        html = self.client.get(reverse("site:home")).content.decode()
        self.assertNotIn("left:-", html)
        self.assertNotIn("10000px", html)

    def test_primary_look_is_on_the_track_button(self):
        nav = quick_nav(header_html(self.client.get(reverse("site:home"))))
        track = re.search(r'<a href="/track/".*?</a>', nav, re.S).group(0)
        self.assertIn("bg-white", track)
        self.assertIn("text-ink-900", track)
