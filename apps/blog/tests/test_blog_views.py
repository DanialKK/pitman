from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.blog.models import Category, Post, PostSlugHistory, Tag
from apps.blog.selectors import get_live_post, live_posts

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


def post(**kw):
    data = dict(title="نوشتهٔ اول", excerpt="خلاصه", content="<p>متن کامل نوشته</p>", status="published")
    data.update(kw)
    return Post.objects.create(**data)


class BlogAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.viewer = User.objects.create_user("v", password="pw", role="viewer")
        cls.editor = User.objects.create_user("e", password="pw", role="editor")
        cls.admin = User.objects.create_user("a", password="pw", role="admin")

    def test_viewer_sees_only_live_posts(self):
        live = post(title="منتشر")
        post(title="پیش‌نویس", status="draft")
        post(title="زمان‌بندی", status="published", published_at=__import__("django.utils.timezone", fromlist=["now"]).now().replace(year=2099))
        self.client.force_login(self.viewer)
        r = self.client.get(reverse("blog:post_list"))
        self.assertEqual([p.pk for p in r.context["posts"]], [live.pk])
        self.assertEqual(self.client.get(reverse("blog:post_detail", args=[live.pk])).status_code, 200)
        draft = Post.objects.get(title="پیش‌نویس")
        self.assertEqual(self.client.get(reverse("blog:post_detail", args=[draft.pk])).status_code, 404)

    def test_viewer_cannot_write(self):
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(reverse("blog:post_create")).status_code, 403)
        self.assertEqual(self.client.get(reverse("blog:category_list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("blog:media_list")).status_code, 403)

    def test_create_publish_and_auto_slug_and_default_category(self):
        self.client.force_login(self.editor)
        r = self.client.post(reverse("blog:post_create"), {
            "title": "تغذیه توله در ماه اول", "excerpt": "کوتاه", "content": "<p>سلام</p>",
            "slug": "puppy-first-month", "status": "draft", "action": "publish", "tags_text": "تغذیه، توله، تغذیه"})
        self.assertEqual(r.status_code, 302, r.context["form"].errors if r.context else "")
        p = Post.objects.get(title="تغذیه توله در ماه اول")
        self.assertEqual(p.status, "published")
        self.assertEqual(p.slug, "puppy-first-month")
        self.assertIsNotNone(p.published_at)
        self.assertEqual(p.author, self.editor)
        self.assertEqual([c.name for c in p.categories.all()], ["بدون دسته‌بندی"])
        self.assertEqual(sorted(t.name for t in p.tags.all()), ["تغذیه", "توله"])

    def test_slug_unique_and_history_redirect(self):
        a = post(title="سلام")
        b = post(title="سلام")
        self.assertNotEqual(a.slug, b.slug)
        b.slug = "old-slug-x"
        b.save()
        old = b.slug
        b.slug = "new-slug-y"
        b.save()
        self.assertTrue(PostSlugHistory.objects.filter(slug=old).exists())
        found, redirect_to = get_live_post(old)
        self.assertEqual((found.pk, redirect_to), (b.pk, "new-slug-y"))

    def test_slug_taken_by_history_is_rejected_in_form(self):
        self.client.force_login(self.editor)
        a = post(title="الف")
        a.slug = "moved"
        a.save()
        b = post(title="ب")
        a.slug = "elsewhere"
        a.save()  # "moved" الان در تاریخچه است
        r = self.client.post(reverse("blog:post_update", args=[b.pk]), {
            "title": "ب", "slug": "moved", "excerpt": "x", "content": "<p>x</p>", "status": "draft", "action": "draft"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("slug", r.context["form"].errors)

    def test_trash_restore_and_admin_only_delete(self):
        p = post()
        self.client.force_login(self.editor)
        self.client.post(reverse("blog:post_trash", args=[p.pk]))
        p.refresh_from_db()
        self.assertEqual(p.status, "trashed")
        self.assertNotIn(p, live_posts())
        self.client.post(reverse("blog:post_restore", args=[p.pk]))
        p.refresh_from_db()
        self.assertEqual(p.status, "draft")
        self.client.post(reverse("blog:post_trash", args=[p.pk]))
        self.assertEqual(self.client.post(reverse("blog:post_delete", args=[p.pk])).status_code, 403)  # فقط مدیر
        self.client.force_login(self.admin)
        self.client.post(reverse("blog:post_delete", args=[p.pk]))
        self.assertFalse(Post.objects.filter(pk=p.pk).exists())

    def test_bulk_publish_and_trash(self):
        a, b = post(title="a", status="draft"), post(title="b", status="draft")
        self.client.force_login(self.editor)
        self.client.post(reverse("blog:post_bulk"), {"action": "publish", "ids": [a.pk, b.pk]})
        self.assertEqual(Post.objects.filter(status="published").count(), 2)
        self.client.post(reverse("blog:post_bulk"), {"action": "trash", "ids": [a.pk]})
        a.refresh_from_db()
        self.assertEqual(a.status, "trashed")

    def test_category_delete_moves_orphans_to_default(self):
        cat = Category.objects.create(name="درباره نژادها")
        p = post()
        p.categories.set([cat])
        self.client.force_login(self.admin)
        self.client.post(reverse("blog:category_delete", args=[cat.pk]))
        self.assertFalse(Category.objects.filter(pk=cat.pk).exists())
        self.assertEqual([c.name for c in Post.objects.get(pk=p.pk).categories.all()], ["بدون دسته‌بندی"])

    def test_category_cannot_be_its_own_descendant(self):
        parent = Category.objects.create(name="والد")
        child = Category.objects.create(name="فرزند", parent=parent)
        self.client.force_login(self.editor)
        r = self.client.post(reverse("blog:category_update", args=[parent.pk]),
                             {"name": "والد", "slug": "", "parent": child.pk, "sort_order": 0})
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(Category.objects.get(pk=parent.pk).parent)

    def test_media_upload_validates_content_not_just_extension(self):
        self.client.force_login(self.editor)
        r = self.client.post(reverse("blog:media_upload"), {"files": [SimpleUploadedFile("fake.png", b"not an image at all")]}, follow=True)
        self.assertContains(r, "محتوای فایل")
        self.assertEqual(__import__("apps.blog.models", fromlist=["Media"]).Media.objects.count(), 0)
        r = self.client.post(reverse("blog:media_upload"), {"files": [SimpleUploadedFile("ok.png", PNG)]}, follow=True)
        self.assertEqual(__import__("apps.blog.models", fromlist=["Media"]).Media.objects.count(), 1)

    def test_media_in_use_cannot_be_deleted(self):
        from apps.blog.models import Media

        m = Media.objects.create(kind="image", external_url="https://cdn.test/a.jpg")
        p = post()
        p.content = f'<img src="https://cdn.test/a.jpg" data-media-id="{m.pk}">'
        p.save()
        self.client.force_login(self.admin)
        self.client.post(reverse("blog:media_delete", args=[m.pk]))
        self.assertTrue(Media.objects.filter(pk=m.pk).exists())

    def test_api_embed_and_browse(self):
        self.client.force_login(self.editor)
        r = self.client.get(reverse("blog:api_embed"), {"url": "https://youtu.be/dQw4w9WgXcQ"})
        self.assertEqual(r.json()["kind"], "iframe")
        self.assertEqual(self.client.get(reverse("blog:api_media_browse")).json()["total"], 0)
        self.assertEqual(self.client.get(reverse("blog:api_media_browse") + "?page=abc").status_code, 200)

    def test_quick_add_category_returns_existing(self):
        self.client.force_login(self.editor)
        Category.objects.create(name="آموزش")
        r = self.client.post(reverse("blog:api_category"), {"name": "آموزش"})
        self.assertTrue(r.json()["existing"])
        self.assertEqual(self.client.post(reverse("blog:api_category"), {"name": "  "}).status_code, 400)

    def test_post_html_is_sanitized_on_save(self):
        p = post(content='<p onclick="x()">ok</p><script>alert(1)</script>')
        self.assertNotIn("script", p.content)
        self.assertNotIn("onclick", p.content)
        self.assertEqual(p.word_count, 1)  # محتوای <script> به‌کلی حذف می‌شود، نه فقط تگ
        self.assertTrue(Tag.objects.count() == 0)
