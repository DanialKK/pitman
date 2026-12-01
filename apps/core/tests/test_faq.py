from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.blog.models import Post, PostFAQ
from apps.core.models import HomeFAQ
from apps.pedigree.models import Breed, Variety, VarietyFAQ


class FAQIndependenceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.viewer = User.objects.create_user("v", password="pw", role="viewer")
        cls.editor = User.objects.create_user("e", password="pw", role="editor")
        cls.admin = User.objects.create_user("a", password="pw", role="admin")
        cls.breed = Breed.objects.create(name="دوبرمن")
        cls.euro = Variety.objects.create(breed=cls.breed, name="اروپایی")
        cls.us = Variety.objects.create(breed=cls.breed, name="آمریکایی")
        cls.post = Post.objects.create(title="نوشته", excerpt="x", content="<p>y</p>", status="published")

    def add(self, kind, parent_pk, question, answer="پاسخ", **extra):
        return self.client.post(reverse("core:faq_manage", args=[kind, parent_pk]),
                                {"question": question, "answer": answer, "sort_order": 0, "is_active": "on", **extra})

    def test_each_owner_has_its_own_list(self):
        self.client.force_login(self.editor)
        self.add("variety", self.euro.pk, "سؤال اروپایی")
        self.add("variety", self.us.pk, "سؤال آمریکایی")
        self.add("post", self.post.pk, "سؤال نوشته")
        self.add("home", 0, "سؤال صفحه اصلی")
        self.assertEqual(list(VarietyFAQ.objects.filter(variety=self.euro).values_list("question", flat=True)), ["سؤال اروپایی"])
        self.assertEqual(list(VarietyFAQ.objects.filter(variety=self.us).values_list("question", flat=True)), ["سؤال آمریکایی"])
        self.assertEqual(list(PostFAQ.objects.values_list("question", flat=True)), ["سؤال نوشته"])
        self.assertEqual(list(HomeFAQ.objects.values_list("question", flat=True)), ["سؤال صفحه اصلی"])
        page = self.client.get(reverse("core:faq_manage", args=["variety", self.euro.pk]))
        self.assertContains(page, "سؤال اروپایی")
        self.assertNotContains(page, "سؤال آمریکایی")
        self.assertNotContains(page, "سؤال نوشته")

    def test_deleting_post_removes_only_its_faqs(self):
        self.client.force_login(self.editor)
        self.add("post", self.post.pk, "حذف می‌شود")
        self.add("variety", self.euro.pk, "می‌ماند")
        self.post.delete()
        self.assertFalse(PostFAQ.objects.exists())
        self.assertTrue(VarietyFAQ.objects.filter(question="می‌ماند").exists())

    def test_permissions(self):
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(reverse("core:faq_manage", args=["home", 0])).status_code, 403)
        self.client.force_login(self.editor)
        self.add("home", 0, "ویرایشگر می‌سازد")
        item = HomeFAQ.objects.get()
        self.assertEqual(self.client.post(reverse("core:faq_delete", args=["home", item.pk])).status_code, 403)
        self.client.force_login(self.admin)
        self.client.post(reverse("core:faq_delete", args=["home", item.pk]))
        self.assertFalse(HomeFAQ.objects.exists())

    def test_edit_keeps_owner(self):
        self.client.force_login(self.editor)
        self.add("variety", self.euro.pk, "قدیمی")
        item = VarietyFAQ.objects.get()
        r = self.client.post(reverse("core:faq_edit", args=["variety", item.pk]),
                             {"question": "جدید", "answer": "پاسخ جدید", "sort_order": 1, "is_active": "on"})
        self.assertEqual(r.status_code, 302)
        item.refresh_from_db()
        self.assertEqual((item.question, item.variety_id), ("جدید", self.euro.pk))

    def test_unknown_kind_is_404_and_bad_parent_404(self):
        self.client.force_login(self.editor)
        self.assertEqual(self.client.get("/faq/nope/0/").status_code, 404)
        self.assertEqual(self.client.get(reverse("core:faq_manage", args=["variety", 99999])).status_code, 404)

    def test_answer_is_escaped_and_inactive_hidden_on_post(self):
        self.client.force_login(self.editor)
        self.add("post", self.post.pk, "خطرناک", answer="<script>alert(1)</script>")
        self.add("post", self.post.pk, "مخفی", is_active=False)
        page = self.client.get(reverse("core:faq_manage", args=["post", self.post.pk]))
        self.assertNotContains(page, "<script>alert(1)</script>")
        self.assertContains(page, "&lt;script&gt;")
        self.client.force_login(self.viewer)  # صفحهٔ نوشته هنوز فقط داخل پنل است (سایت عمومی مرحلهٔ بعد)
        public = self.client.get(self.post.get_absolute_url())
        self.assertEqual(public.status_code, 200)
        self.assertNotContains(public, "مخفی")

    def test_hooks_exist_on_existing_screens(self):
        self.client.force_login(self.admin)  # لیست زیررده‌ها فقط برای مدیر است
        self.assertContains(self.client.get(reverse("pedigree:lookup_list", args=["varieties"])), "سؤال‌ها")
        self.client.force_login(self.editor)
        self.assertContains(self.client.get(reverse("blog:post_update", args=[self.post.pk])), "سؤال‌ها")
        self.client.force_login(self.admin)  # تنظیمات مجموعه فقط برای مدیر است
        self.assertContains(self.client.get(reverse("core:settings")), "سؤال‌های متداول صفحهٔ اصلی")
