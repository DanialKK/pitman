from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.core.dashboard import group_widgets
from apps.core.models import KennelSettings
from apps.pedigree.tests.factories import make_dog


class DashboardLayoutTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.viewer = User.objects.create_user("v", password="pw", role="viewer")
        cls.editor = User.objects.create_user("e", password="pw", role="editor")

    def test_group_widgets_splits_stats_and_boxes(self):
        g = group_widgets([{"size": "stat"}, {"size": "box"}, {"size": "full"}, {}])
        self.assertEqual((len(g["stat"]), len(g["box"])), (1, 3))
        self.assertEqual([w["size"] for w in g["box"]], ["box", "full", "box"])

    def test_editor_dashboard_has_six_equal_stats_and_fixed_height_boxes(self):
        self.client.force_login(self.editor)
        page = self.client.get(reverse("core:dashboard"))
        self.assertEqual(page.status_code, 200)
        self.assertEqual(len(page.context["stats"]), 7)  # + کارت نظرهای در انتظار
        orders = [w["order"] for w in page.context["stats"]]
        self.assertEqual(orders, sorted(orders))
        sizes = {w["size"] for w in page.context["boxes"]}
        self.assertEqual(sizes, {"box", "full"})
        self.assertGreaterEqual(len(page.context["boxes"]), 7)
        # همهٔ جعبه‌ها ارتفاع ثابت دارند
        self.assertEqual(page.content.decode().count('h-80 min-h-0'), len(page.context["boxes"]))
        self.assertContains(page, "grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6")

    def test_viewer_dashboard_has_no_contact_widgets(self):
        self.client.force_login(self.viewer)
        page = self.client.get(reverse("core:dashboard"))
        self.assertEqual(page.status_code, 200)
        keys = [w["key"] for w in page.context["stats"] + page.context["boxes"]]
        self.assertNotIn("contact_unread", keys)
        self.assertNotIn("contact_latest", keys)

    def test_quick_actions_by_role(self):
        self.client.force_login(self.editor)
        page = self.client.get(reverse("core:dashboard"))
        labels = [a.label for a in page.context["quick_actions"]]
        self.assertEqual(labels, ["ثبت سگ", "ثبت جفت‌گیری", "ثبت زایمان", "نوشتهٔ جدید"])
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(reverse("core:dashboard")).context["quick_actions"], [])

    def test_stats_values(self):
        make_dog("A", "F", role="breeder_ready")
        make_dog("B", "M", role="puppy_for_sale", contact_button_enabled=True)
        make_dog("C", "M", status="sold")
        self.client.force_login(self.editor)
        stats = {w["key"]: w["context"] for w in self.client.get(reverse("core:dashboard")).context["stats"]}
        self.assertEqual(stats["p_in_kennel"]["value"], 2)
        self.assertEqual(stats["p_ready"]["value"], 1)
        self.assertEqual(stats["p_for_sale"]["value"], 1)
        self.assertIn("1 دکمهٔ تماس فعال", stats["p_for_sale"]["hint"])


class ContactSettingsTests(TestCase):
    def test_contact_and_about_fields_saved(self):
        from apps.blog.models import Media

        admin = User.objects.create_user("a", password="pw", role="admin")
        self.client.force_login(admin)
        about = Media.objects.create(external_url="https://x.test/a.jpg", kind="image")
        r = self.client.post(reverse("core:settings"), {
            "name": "پیت من", "name_en": "Pit Man", "short_description": "کوتاه", "default_generations": 4,
            "about_title": "داستان ما", "full_description": "متن", "about_image": about.pk,
            "phone": "021", "email": "info@pitman.test", "whatsapp": "0912", "telegram": "@pitman",
            "instagram": "pitman.kennel", "address": "تهران", "working_hours": "شنبه تا چهارشنبه ۹ تا ۱۷",
            "map_url": "https://www.google.com/maps/embed?pb=x"})
        self.assertEqual(r.status_code, 302, r.context["form"].errors if r.context else "")
        ks = KennelSettings.load()
        self.assertEqual((ks.about_title, ks.email, ks.whatsapp, ks.telegram, ks.instagram), ("داستان ما", "info@pitman.test", "0912", "@pitman", "pitman.kennel"))
        self.assertEqual((ks.working_hours, ks.map_url, ks.about_image_src), ("شنبه تا چهارشنبه ۹ تا ۱۷", "https://www.google.com/maps/embed?pb=x", "https://x.test/a.jpg"))
        page = self.client.get(reverse("core:settings"))
        self.assertContains(page, "معرفی ما")
        self.assertContains(page, "تماس با ما")

    def test_invalid_email_rejected(self):
        admin = User.objects.create_user("a", password="pw", role="admin")
        self.client.force_login(admin)
        r = self.client.post(reverse("core:settings"), {"name": "x", "about_title": "t", "default_generations": 4, "email": "bad"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("email", r.context["form"].errors)

    def test_about_title_and_image_on_home(self):
        ks = KennelSettings.load()
        ks.about_title, ks.full_description, ks.about_image_url = "داستان ما", "متن کامل", "https://x.test/a.jpg"
        ks.save()
        page = self.client.get(reverse("site:home"))
        self.assertContains(page, "داستان ما")
        self.assertContains(page, "https://x.test/a.jpg")
