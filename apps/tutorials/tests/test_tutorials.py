import datetime as dt
import os
from unittest import mock

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import User
from apps.filestore.models import StorageConfig
from apps.tutorials.models import Tutorial
from apps.tutorials.video import resolve_video

MP4 = b"\x00\x00\x00\x18ftypmp42" + b"0" * 64


def make(title="آموزش اول", **kw):
    data = dict(title=title, description="توضیح", video_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ")
    data.update(kw)
    return Tutorial.objects.create(**data)


class ResolveVideoTests(TestCase):
    def test_youtube_variants(self):
        for url in ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "https://youtu.be/dQw4w9WgXcQ",
                    "https://m.youtube.com/watch?v=dQw4w9WgXcQ&t=10", "https://www.youtube.com/shorts/dQw4w9WgXcQ",
                    "https://www.youtube.com/embed/dQw4w9WgXcQ"):
            r = resolve_video(url)
            self.assertEqual(r, {"kind": "iframe", "src": "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"}, url)

    def test_vimeo_and_aparat(self):
        self.assertEqual(resolve_video("https://vimeo.com/123456")["src"], "https://player.vimeo.com/video/123456")
        self.assertEqual(resolve_video("https://www.aparat.com/v/AbC123")["src"],
                         "https://www.aparat.com/video/video/embed/videohash/AbC123/vt/frame")

    def test_direct_and_unknown_and_empty(self):
        self.assertEqual(resolve_video("https://cdn.test/a/b.MP4")["kind"], "video")
        self.assertEqual(resolve_video("https://example.test/page")["kind"], "link")
        self.assertEqual(resolve_video("")["kind"], "none")

    def test_untrusted_hosts_and_bad_ids_never_iframe(self):
        for url in ("https://evil.test/watch?v=dQw4w9WgXcQ", "https://youtube.com.evil.test/watch?v=dQw4w9WgXcQ",
                    "https://www.youtube.com/watch?v=<script>", "https://vimeo.com/notnumeric",
                    "https://www.aparat.com/v/../../x", "javascript:alert(1)"):
            self.assertNotEqual(resolve_video(url)["kind"], "iframe", url)


class ModelTests(TestCase):
    def test_exactly_one_video_source(self):
        with self.assertRaises(ValidationError):
            Tutorial(title="x", description="y").full_clean()
        both = Tutorial(title="x", description="y", video_url="https://a.test/v.mp4",
                        video_file=SimpleUploadedFile("a.mp4", MP4))
        with self.assertRaises(ValidationError):
            both.full_clean()

    def test_upload_validation(self):
        bad = Tutorial(title="x", description="y", video_file=SimpleUploadedFile("a.exe", b"MZ"))
        with self.assertRaises(ValidationError) as cm:
            bad.full_clean()
        self.assertIn("video_file", cm.exception.message_dict)
        with override_settings(MEDIA_MAX_VIDEO_MB=0):
            big = Tutorial(title="x", description="y", video_file=SimpleUploadedFile("a.mp4", MP4))
            with self.assertRaises(ValidationError):
                big.full_clean()

    def test_upload_goes_local_and_is_deleted_with_record(self):
        t = Tutorial(title="x", description="y", video_file=SimpleUploadedFile("a.mp4", MP4))
        t.full_clean()
        t.save()
        self.assertIsNone(t.storage_config)
        path = os.path.join(settings.MEDIA_ROOT, t.video_file.name)
        self.assertTrue(os.path.exists(path))
        self.assertTrue(t.video_file.name.startswith("tutorials/"))
        self.assertEqual(t.player["kind"], "video")
        t.delete()
        self.assertFalse(os.path.exists(path))

    def test_replacing_file_deletes_old_and_switching_to_link_deletes_file(self):
        t = Tutorial(title="x", description="y", video_file=SimpleUploadedFile("a.mp4", MP4))
        t.save()
        old = os.path.join(settings.MEDIA_ROOT, t.video_file.name)
        t.video_file = SimpleUploadedFile("b.mp4", MP4)
        t.save()
        self.assertFalse(os.path.exists(old))
        new = os.path.join(settings.MEDIA_ROOT, t.video_file.name)
        self.assertTrue(os.path.exists(new))
        t.video_file = None
        t.video_url = "https://youtu.be/dQw4w9WgXcQ"
        t.save()
        self.assertFalse(os.path.exists(new))
        t.refresh_from_db()
        self.assertFalse(t.video_file)
        self.assertEqual(t.player["kind"], "iframe")

    def test_records_active_s3_config_on_upload(self):
        cfg = StorageConfig.objects.create(name="s3", bucket_name="b", access_key_id="a", secret_access_key="s",
                                           region_name="us-east-1", last_test_ok=True)
        cfg.is_active = True
        cfg.save()
        fake = mock.MagicMock()
        fake.save.side_effect = lambda name, content, max_length=None: name
        fake.url.side_effect = lambda name: f"https://cdn.test/{name}"
        with mock.patch("apps.filestore.storage.storage_for", return_value=fake):
            t = Tutorial(title="x", description="y", video_file=SimpleUploadedFile("a.mp4", MP4))
            t.save()
        self.assertEqual(t.storage_config_id, cfg.pk)
        with mock.patch("apps.tutorials.models.storage_for", return_value=fake):
            self.assertTrue(t.video_source.startswith("https://cdn.test/tutorials/"))


class ViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.viewer = User.objects.create_user("v", password="pw", role="viewer")
        cls.editor = User.objects.create_user("e", password="pw", role="editor")
        cls.admin = User.objects.create_user("a", password="pw", role="admin")

    def test_login_required_and_nav(self):
        self.assertEqual(self.client.get(reverse("tutorials:list")).status_code, 302)
        self.client.force_login(self.viewer)
        self.assertContains(self.client.get(reverse("core:dashboard")), 'href="/tutorials/"')

    def test_viewer_sees_only_published(self):
        pub, draft = make("منتشر"), make("پیش‌نویس", is_published=False)
        self.client.force_login(self.viewer)
        r = self.client.get(reverse("tutorials:list"))
        self.assertEqual([t.title for t in r.context["tutorials"]], ["منتشر"])
        self.assertEqual(self.client.get(draft.get_absolute_url()).status_code, 404)
        self.assertEqual(self.client.get(pub.get_absolute_url()).status_code, 200)
        self.client.force_login(self.editor)
        r = self.client.get(reverse("tutorials:list"))
        self.assertEqual(len(r.context["tutorials"]), 2)
        self.assertEqual(self.client.get(draft.get_absolute_url()).status_code, 200)

    def test_detail_renders_player_kinds(self):
        self.client.force_login(self.viewer)
        yt = make("yt")
        self.assertContains(self.client.get(yt.get_absolute_url()), "youtube-nocookie.com/embed/dQw4w9WgXcQ")
        direct = make("direct", video_url="https://cdn.test/v.mp4")
        self.assertContains(self.client.get(direct.get_absolute_url()), "<video")
        link = make("link", video_url="https://example.test/page")
        self.assertContains(self.client.get(link.get_absolute_url()), "باز کردن فیلم")

    def test_search_and_ordering(self):
        make("قدیمی", published_on=dt.date(2025, 1, 1), description="درباره تغذیه")
        make("جدید", published_on=dt.date(2026, 1, 1), description="درباره واکسن")
        self.client.force_login(self.viewer)
        r = self.client.get(reverse("tutorials:list"))
        self.assertEqual([t.title for t in r.context["tutorials"]], ["جدید", "قدیمی"])
        r = self.client.get(reverse("tutorials:list"), {"q": "تغذیه"})
        self.assertEqual([t.title for t in r.context["tutorials"]], ["قدیمی"])

    def test_permissions(self):
        t = make()
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(reverse("tutorials:create")).status_code, 403)
        self.assertEqual(self.client.get(reverse("tutorials:update", args=[t.pk])).status_code, 403)
        self.client.force_login(self.editor)
        self.assertEqual(self.client.get(reverse("tutorials:create")).status_code, 200)
        self.assertEqual(self.client.post(reverse("tutorials:delete", args=[t.pk])).status_code, 403)
        self.client.force_login(self.admin)
        self.client.post(reverse("tutorials:delete", args=[t.pk]))
        self.assertFalse(Tutorial.objects.exists())

    def test_create_with_link_and_with_upload(self):
        self.client.force_login(self.editor)
        r = self.client.post(reverse("tutorials:create"), {
            "title": "تغذیه", "description": "متن", "video_url": "https://youtu.be/dQw4w9WgXcQ",
            "published_on": "2026-02-01", "is_published": "on"})
        self.assertEqual(r.status_code, 302)
        t = Tutorial.objects.get(title="تغذیه")
        self.assertEqual(t.author, self.editor)
        r = self.client.post(reverse("tutorials:create"), {
            "title": "آپلودی", "description": "متن", "published_on": "2026-02-01", "is_published": "on",
            "video_file": SimpleUploadedFile("a.mp4", MP4, content_type="video/mp4")})
        self.assertEqual(r.status_code, 302, r.context["form"].errors if r.context else "")
        up = Tutorial.objects.get(title="آپلودی")
        self.assertTrue(up.video_file)
        self.assertContains(self.client.get(up.get_absolute_url()), "<video")
        up.delete()

    def test_create_requires_exactly_one_video(self):
        self.client.force_login(self.editor)
        r = self.client.post(reverse("tutorials:create"), {"title": "x", "description": "y", "published_on": "2026-02-01"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Tutorial.objects.exists())

    def test_upload_failure_is_shown_not_500(self):
        self.client.force_login(self.editor)
        with mock.patch("apps.tutorials.models.Tutorial.save", side_effect=ConnectionError("down")):
            r = self.client.post(reverse("tutorials:create"), {
                "title": "x", "description": "y", "published_on": "2026-02-01",
                "video_file": SimpleUploadedFile("a.mp4", MP4)})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "ناموفق")

    def test_form_page_shows_storage_label(self):
        self.client.force_login(self.editor)
        self.assertContains(self.client.get(reverse("tutorials:create")), "سرور اصلی (محلی)")
