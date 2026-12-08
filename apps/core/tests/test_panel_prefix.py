from django.test import TestCase
from django.urls import NoReverseMatch, resolve, reverse

from apps.accounts.models import User

PANEL_ROUTES = {
    "core:dashboard": "/panel/",
    "core:settings": "/panel/settings/",
    "pedigree:dog_list": "/panel/dogs/",
    "pedigree:sales_list": "/panel/sales/",
    "pedigree:litter_list": "/panel/litters/",
    "pedigree:person_list": "/panel/people/",
    "pedigree:lookup_index": "/panel/lookups/",
    "pedigree:breed_browse": "/panel/breeds/",
    "blog:post_list": "/panel/blog/",
    "contact:message_list": "/panel/messages/",
    "comments:list": "/panel/comments/",
    "breeding:mating_list": "/panel/breeding/",
}

# "/dogs/" is public from step 2 on, so it is not listed here.
OLD_ROOT_PATHS = (
    "/dashboard/", "/settings/", "/faq/home/1/", "/sales/", "/litters/", "/people/", "/lookups/",
    "/breeds/", "/blog/", "/messages/", "/comments/", "/breeding/", "/events/", "/reports/",
    "/accounts/login/", "/accounts/logout/",
)


class PanelPrefixTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user("adm", password="pw", role="admin")

    def test_route_names_resolve_under_panel(self):
        for name, path in PANEL_ROUTES.items():
            self.assertEqual(reverse(name), path, name)
        self.assertEqual(reverse("accounts:login"), "/panel/login/")
        self.assertEqual(reverse("accounts:logout"), "/panel/logout/")
        self.assertEqual(reverse("core:faq_manage", args=["home", 1]), "/panel/faq/home/1/")
        self.assertEqual(reverse("blog:api_media_upload"), "/panel/blog/api/media/upload/")
        self.assertEqual(reverse("pedigree:dog_detail", args=[5]), "/panel/dogs/5/")

    def test_public_routes_stay_at_root(self):
        self.assertEqual(reverse("site:home"), "/")
        self.assertEqual(resolve("/").view_name, "site:home")
        self.assertEqual(reverse("comments:submit", args=["dog", 1]), "/comments/submit/dog/1/")
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_core_home_is_gone(self):
        with self.assertRaises(NoReverseMatch):
            reverse("core:" + "home")

    def test_panel_pages_redirect_anonymous_to_panel_login(self):
        for name in PANEL_ROUTES:
            r = self.client.get(reverse(name))
            self.assertEqual(r.status_code, 302, name)
            self.assertTrue(r["Location"].startswith("/panel/login/?next=/panel/"), (name, r["Location"]))

    def test_panel_pages_open_when_logged_in(self):
        self.client.force_login(self.admin)
        for name in PANEL_ROUTES:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_old_root_panel_paths_are_404(self):
        for path in OLD_ROOT_PATHS:
            self.assertEqual(self.client.get(path).status_code, 404, path)
        self.client.force_login(self.admin)
        for path in OLD_ROOT_PATHS:
            self.assertEqual(self.client.get(path).status_code, 404, path)

    def test_logged_in_login_visit_redirects_to_dashboard(self):
        self.client.force_login(self.admin)
        r = self.client.get(reverse("accounts:login"))
        self.assertRedirects(r, "/panel/", fetch_redirect_response=False)

    def test_login_page_has_no_panel_chrome(self):
        r = self.client.get(reverse("accounts:login"))
        self.assertEqual(r.status_code, 200)
        self.assertNotContains(r, 'aria-label="منوی اصلی"')
        self.assertNotContains(r, "/panel/dogs/")

    def test_login_and_logout_redirects(self):
        r = self.client.post(reverse("accounts:login"), {"username": "adm", "password": "pw"})
        self.assertRedirects(r, "/panel/", fetch_redirect_response=False)
        r = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(r, "/", fetch_redirect_response=False)

    def test_sidebar_links_and_active_state_use_panel_prefix(self):
        self.client.force_login(self.admin)
        items = self.client.get(reverse("core:dashboard")).context["nav_items"]
        self.assertTrue(items)
        self.assertTrue(all(i["url"].startswith("/panel/") for i in items))
        by_url = {i["url"]: i for i in self.client.get("/panel/dogs/").context["nav_items"]}
        self.assertTrue(by_url["/panel/dogs/"]["active"])
        self.assertFalse(by_url["/panel/"]["active"])
        self.assertFalse(by_url["/panel/litters/"]["active"])

    def test_robots_closes_only_the_panel_prefix(self):
        body = self.client.get("/robots.txt").content.decode()
        self.assertIn("Disallow: /panel/\n", body)
        for old in ("/dashboard/", "/accounts/", "/blog/", "/dogs/", "/breeds/"):
            self.assertNotIn(f"Disallow: {old}", body, old)
