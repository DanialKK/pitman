from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.pedigree.tests.factories import make_dog


class TrackSearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.dog = make_dog("Rocky", "M", is_public=True)

    def test_search_page_is_public_and_in_menu(self):
        r = self.client.get(reverse("site:track"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'name="code"')
        self.assertEqual(reverse("site:track"), "/track/")
        self.assertContains(r, 'name="robots" content="noindex,follow"')

    def test_menu_has_track_link_on_public_pages(self):
        for url in (reverse("site:home"), reverse("site:track"), reverse("site:dog_detail", args=[self.dog.slug]),
                    reverse("site:rules"), reverse("site:contact")):
            r = self.client.get(url)
            self.assertContains(r, reverse("site:track"), msg_prefix=url)
            self.assertContains(r, "استعلام و رهگیری", msg_prefix=url)

    def test_valid_code_goes_to_track_url_then_profile(self):
        for raw in (self.dog.code, self.dog.code.lower(), self.dog.display_code, f" {self.dog.display_code.lower()} "):
            r = self.client.get(reverse("site:track"), {"code": raw})
            self.assertRedirects(r, f"/track/{self.dog.code}/", fetch_redirect_response=False)
        r = self.client.get(f"/track/{self.dog.code}/")
        self.assertRedirects(r, reverse("site:dog_detail", args=[self.dog.slug]))

    def test_profile_shows_the_code(self):
        r = self.client.get(reverse("site:dog_detail", args=[self.dog.slug]))
        self.assertContains(r, self.dog.display_code)

    def test_malformed_code_shows_message(self):
        r = self.client.get(reverse("site:track"), {"code": "abc"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "کد واردشده معتبر نیست")

    def test_entered_text_is_escaped(self):
        r = self.client.get(reverse("site:track"), {"code": '"><script>alert(1)</script>'})
        self.assertNotContains(r, "<script>alert(1)</script>")

    def test_unknown_and_non_public_codes_are_indistinguishable(self):
        hidden = make_dog("Hidden", "M")  # is_public=False
        for code in (hidden.code, "AAAAAAAA"):
            r = self.client.get(f"/track/{code}/")
            self.assertEqual(r.status_code, 404, code)
            self.assertContains(r, "این سگ وجود ندارد", status_code=404)
            self.assertNotContains(r, "Hidden", status_code=404)
        # از طریق فرم جستجو هم همین
        r = self.client.get(reverse("site:track"), {"code": hidden.code}, follow=True)
        self.assertEqual(r.status_code, 404)
        self.assertContains(r, "این سگ وجود ندارد", status_code=404)

    def test_dog_made_private_again_stops_resolving(self):
        self.dog.is_public = False
        self.dog.save()
        self.assertEqual(self.client.get(f"/track/{self.dog.code}/").status_code, 404)

    def test_lowercase_url_redirects_to_canonical(self):
        r = self.client.get(f"/track/{self.dog.display_code.lower()}/")
        self.assertRedirects(r, f"/track/{self.dog.code}/", fetch_redirect_response=False)

    def test_garbage_codes_are_404_not_500(self):
        for junk in ("x", "12345678901234567890", "K7M2QXO1"):
            self.assertEqual(self.client.get(f"/track/{junk}/").status_code, 404, junk)

    def test_menu_login_link_for_anonymous_and_panel_for_users(self):
        self.assertContains(self.client.get(reverse("site:track")), reverse("accounts:login"))
        User.objects.create_user("u", "u@example.com", "pw")
        self.client.login(username="u", password="pw")
        self.assertContains(self.client.get(reverse("site:track")), reverse("core:dashboard"))
