import time

from django.core import signing
from django.core.cache import cache
from django.template import Context, Template
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.blog.models import Post
from apps.comments import services, spam
from apps.comments.models import BlockedKeyword, Comment
from apps.comments.spam import make_token
from apps.comments.targets import content_type_for
from apps.pedigree.tests.factories import make_dog


def old_token(seconds_ago=10):
    return signing.dumps(time.time() - seconds_ago, salt=spam.TOKEN_SALT)


def form_data(**kw):
    data = {"name": "علی رضایی", "email": "", "phone": "", "body": "نظر خوبی دارم، ممنون",
            "website": "", "token": old_token()}
    data.update(kw)
    return data


class SpamRulesTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_token_too_fast_and_expired_and_forged(self):
        self.assertFalse(spam.check_token(signing.dumps(time.time(), salt=spam.TOKEN_SALT))[0])
        self.assertTrue(spam.check_token(old_token(10))[0])
        from unittest import mock

        with mock.patch("time.time", return_value=time.time() - spam.TOKEN_MAX_AGE - 60):
            expired = signing.dumps(time.time(), salt=spam.TOKEN_SALT)
        self.assertFalse(spam.check_token(expired)[0])
        self.assertFalse(spam.check_token("forged:token")[0])
        self.assertFalse(spam.check_token("")[0])

    def test_rate_limits_per_ip(self):
        h = spam.ip_hash("1.2.3.4")
        for _ in range(3):
            spam.check_rate(h)
        with self.assertRaises(spam.RateLimited):
            spam.check_rate(h)
        spam.check_rate(spam.ip_hash("5.6.7.8"))  # IP دیگر آزاد است

    def test_scoring(self):
        self.assertEqual(spam.score("سلام، توله‌ها خوبند", [])[0], 0)
        pts, reasons = spam.score("سایت ما https://spam.test و http://a.test و www.b.test", [])
        self.assertGreaterEqual(pts, 5)
        self.assertIn("لینک زیاد", reasons)
        self.assertGreaterEqual(spam.score("سلام buy-now یک بار", ["buy-now"])[0], 3)
        self.assertGreaterEqual(spam.score("aaaaaaaaaaaaaa", [])[0], 2)
        self.assertGreaterEqual(spam.score("!!!???", [])[0], 3)

    def test_phone_normalization(self):
        self.assertEqual(spam.normalize_phone("۰۹۱۲ ۱۲۳ ۴۵۶۷"), "09121234567")
        self.assertEqual(spam.normalize_phone("+98 912-123-4567"), "+989121234567")
        self.assertEqual(spam.normalize_phone(""), "")


class PublicSubmitTests(TestCase):
    def setUp(self):
        cache.clear()
        self.dog = make_dog("Luna", "F")
        self.post = Post.objects.create(title="نوشته", excerpt="x", content="<p>متن</p>", status="published")

    def submit(self, target, **kw):
        kind = "dog" if target is self.dog else "post"
        return self.client.post(reverse("comments:submit", args=[kind, target.pk]), form_data(**kw))

    def test_anonymous_comment_goes_to_pending_and_is_not_public_until_approved(self):
        r = self.submit(self.dog)
        self.assertEqual(r.status_code, 302)
        c = Comment.objects.get()
        self.assertEqual((c.status, c.target), ("pending", self.dog))
        self.assertNotIn(c, services.approved_for(self.dog))
        services.moderate(c, "approve")
        self.assertIn(c, services.approved_for(self.dog))

    def test_email_and_phone_are_optional(self):
        self.submit(self.post)
        c = Comment.objects.get()
        self.assertEqual((c.email, c.phone), ("", ""))
        self.assertEqual(c.status, "pending")

    def test_invalid_email_and_phone_rejected_by_form(self):
        self.submit(self.post, email="bad-email", phone="12")
        self.assertFalse(Comment.objects.exists())

    def test_honeypot_becomes_spam_silently(self):
        r = self.submit(self.post, website="http://bot.test")
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Comment.objects.get().status, "spam")

    def test_too_fast_and_bad_token_rejected(self):
        self.submit(self.post, token=signing.dumps(time.time(), salt=spam.TOKEN_SALT))
        self.assertFalse(Comment.objects.exists())
        self.submit(self.post, token="x")
        self.assertFalse(Comment.objects.exists())

    def test_rate_limit_enforced_via_endpoint(self):
        for i in range(4):
            self.submit(self.post, body=f"نظر شماره {i} برای تست")
        self.assertEqual(Comment.objects.count(), 3)

    def test_duplicate_rejected(self):
        self.submit(self.post, body="همین متن دوباره")
        self.submit(self.post, body="همین متن دوباره")
        self.assertEqual(Comment.objects.count(), 1)

    def test_link_spam_and_blocked_word_become_spam(self):
        BlockedKeyword.objects.create(word="قرصِ ارزان")
        self.submit(self.post, body="خرید از https://a.test و http://b.test و www.c.test")
        self.submit(self.post, body="این قرصِ ارزان را بخرید")
        self.assertEqual(set(Comment.objects.values_list("status", flat=True)), {"spam"})
        self.assertFalse(services.approved_for(self.post).exists())

    @override_settings(COMMENTS_AUTO_APPROVE=True)
    def test_auto_approve_only_for_clean_comments(self):
        self.submit(self.post, body="نظر کاملاً عادی و بی‌خطر")
        self.assertEqual(Comment.objects.get().status, "approved")

    def test_unknown_kind_is_404(self):
        self.assertEqual(self.client.post("/comments/submit/nope/1/", form_data()).status_code, 404)

    def test_comments_block_renders_only_approved(self):
        c = services.create_public(self.post, form_data(body="هنوز تأیید نشده"), token=old_token(), ip="9.9.9.9")
        ok = services.create_public(self.post, form_data(body="تأییدشده برای نمایش", name="مریم"), token=old_token(), ip="8.8.8.8")
        services.moderate(ok, "approve")
        html = Template("{% load comment_tags %}{% comments_block post %}").render(Context({"post": self.post, "request": None}))
        self.assertIn("تأییدشده برای نمایش", html)
        self.assertNotIn("هنوز تأیید نشده", html)
        self.assertIn('name="website"', html)  # فیلد مخفی باید وجود داشته باشد
        self.assertIn("اگر نیاز به پاسخ", html)


class PanelModerationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.viewer = User.objects.create_user("v", password="pw", role="viewer")
        cls.editor = User.objects.create_user("e", password="pw", role="editor")
        cls.admin = User.objects.create_user("a", password="pw", role="admin")

    def setUp(self):
        cache.clear()
        self.dog = make_dog("Luna", "F")
        self.post = Post.objects.create(title="نوشته", excerpt="x", content="<p>متن</p>", status="published")
        self.c_dog = Comment.objects.create(target=self.dog, name="الف", body="نظر دربارهٔ سگ", email="a@b.co")
        self.c_post = Comment.objects.create(target=self.post, name="ب", body="نظر دربارهٔ نوشته", phone="09121234567")

    def test_permissions(self):
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(reverse("comments:list")).status_code, 403)
        self.client.force_login(self.editor)
        self.assertEqual(self.client.get(reverse("comments:list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("comments:blocked_list")).status_code, 403)
        self.assertEqual(self.client.post(reverse("comments:delete", args=[self.c_dog.pk])).status_code, 403)

    def test_grouping_by_dog_and_post(self):
        self.client.force_login(self.editor)
        dogs = self.client.get(reverse("comments:list"), {"kind": "dog", "status": "pending"})
        self.assertEqual([c.pk for c in dogs.context["items"]], [self.c_dog.pk])
        posts = self.client.get(reverse("comments:list"), {"kind": "post", "status": "pending"})
        self.assertEqual([c.pk for c in posts.context["items"]], [self.c_post.pk])
        tabs = {k: n for k, _, n in dogs.context["kind_tabs"]}
        self.assertEqual((tabs[""], tabs["dog"], tabs["post"]), (2, 1, 1))

    def test_actions_approve_reject_spam_and_back(self):
        self.client.force_login(self.editor)
        url = reverse("comments:action", args=[self.c_dog.pk])
        self.client.post(url, {"action": "approve"})
        self.c_dog.refresh_from_db()
        self.assertEqual((self.c_dog.status, self.c_dog.moderated_by), ("approved", self.editor))
        self.assertIsNotNone(self.c_dog.approved_at)
        self.client.post(url, {"action": "reject"})
        self.c_dog.refresh_from_db()
        self.assertIsNone(self.c_dog.approved_at)
        self.client.post(url, {"action": "spam"})
        self.c_dog.refresh_from_db()
        self.assertEqual(self.c_dog.status, "spam")
        self.client.post(url, {"action": "hack"})
        self.c_dog.refresh_from_db()
        self.assertEqual(self.c_dog.status, "spam")

    def test_edit_sets_admin_reply_and_status(self):
        self.client.force_login(self.editor)
        r = self.client.post(reverse("comments:update", args=[self.c_post.pk]), {
            "name": "ب", "email": "", "phone": "۰۹۱۲۱۲۳۴۵۶۷", "body": "نظر دربارهٔ نوشته",
            "status": "approved", "admin_reply": "ممنون، پاسخ داده شد"})
        self.assertEqual(r.status_code, 302, r.context["form"].errors if r.context else "")
        self.c_post.refresh_from_db()
        self.assertEqual((self.c_post.status, self.c_post.phone, self.c_post.admin_reply), ("approved", "09121234567", "ممنون، پاسخ داده شد"))
        self.assertIsNotNone(self.c_post.replied_at)
        self.assertIn(self.c_post, services.approved_for(self.post))

    def test_manual_create_for_dog_is_approved(self):
        self.client.force_login(self.editor)
        r = self.client.post(reverse("comments:create"), {
            "target_kind": "dog", "target_id": self.dog.pk, "name": "تلفنی", "email": "", "phone": "09120000000",
            "body": "ثبت شده از تماس تلفنی", "status": "approved", "admin_reply": ""})
        self.assertEqual(r.status_code, 302, r.context["form"].errors if r.context else "")
        c = Comment.objects.get(name="تلفنی")
        self.assertEqual((c.target, c.status), (self.dog, "approved"))

    def test_manual_create_rejects_missing_target(self):
        self.client.force_login(self.editor)
        r = self.client.post(reverse("comments:create"), {
            "target_kind": "post", "target_id": 999999, "name": "x", "body": "متن کافی", "status": "pending"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("target_id", r.context["form"].errors)

    def test_delete_admin_only_and_removed_with_target(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("comments:delete", args=[self.c_post.pk]))
        self.assertFalse(Comment.objects.filter(pk=self.c_post.pk).exists())
        self.post.delete()  # نوشته حذف شد؛ نظرهایش هم باید حذف شوند
        self.assertFalse(Comment.objects.filter(content_type=content_type_for("post")).exists())
        self.assertTrue(Comment.objects.filter(pk=self.c_dog.pk).exists())

    def test_dog_delete_removes_its_comments(self):
        self.dog.delete()
        self.assertFalse(Comment.objects.filter(pk=self.c_dog.pk).exists())

    def test_blocked_keyword_crud_and_normalization(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("comments:blocked_create"), {"word": "  قرص   ارزان ", "is_active": "on"})
        self.assertTrue(BlockedKeyword.objects.filter(word="قرص ارزان").exists())
        r = self.client.post(reverse("comments:blocked_create"), {"word": "قرص ارزان", "is_active": "on"})
        self.assertEqual(r.status_code, 200)
        kw = BlockedKeyword.objects.get(word="قرص ارزان")
        self.client.post(reverse("comments:blocked_delete", args=[kw.pk]))
        self.assertFalse(BlockedKeyword.objects.exists())

    def test_dashboard_widget_and_nav_badge(self):
        self.client.force_login(self.editor)
        page = self.client.get(reverse("core:dashboard"))
        self.assertContains(page, "نظر در انتظار بررسی")
        self.assertEqual([i["badge"] for i in page.context["nav_items"] if i["url"] == "/panel/comments/"], [2])
        self.client.force_login(self.viewer)
        self.assertNotContains(self.client.get(reverse("core:dashboard")), 'href="/panel/comments/"')

    def test_post_preview_shows_comment_section(self):
        self.client.force_login(self.editor)
        page = self.client.get(reverse("blog:post_detail", args=[self.post.pk]))
        self.assertContains(page, 'id="comments"')
