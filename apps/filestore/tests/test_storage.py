import os
import shutil
import tempfile
from unittest import mock

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import User
from apps.filestore.models import StorageConfig
from apps.filestore.services import active_label, storage_for, test_connection
from apps.filestore.storage import get_media_storage
from apps.pedigree.models import DogMedia
from apps.pedigree.services.media import create_media_batch
from apps.pedigree.tests.factories import make_dog

PNG = (b"\x89PNG\r\n\x1a\n" + b"0" * 64)


def s3_config(name="s3-a", **kw):
    defaults = dict(
        name=name, endpoint_url="https://s3.example.test", region_name="us-east-1", bucket_name="bkt",
        access_key_id="AK", secret_access_key="SK", key_prefix="pitman/", addressing_style="path",
    )
    defaults.update(kw)
    return StorageConfig.objects.create(**defaults)


def activate(cfg):
    StorageConfig.objects.filter(pk=cfg.pk).update(last_test_ok=True)
    cfg.refresh_from_db()
    cfg.is_active = True
    cfg.save()
    return cfg


class StorageConfigTests(TestCase):
    def test_no_active_config_means_local(self):
        self.assertEqual(active_label(), "سرور اصلی (محلی)")

    def test_only_one_active(self):
        a, b = activate(s3_config("a")), s3_config("b")
        activate(b)
        a.refresh_from_db()
        self.assertFalse(a.is_active)
        self.assertEqual(StorageConfig.objects.filter(is_active=True).count(), 1)
        self.assertEqual(active_label(), "S3: b")

    def test_cannot_activate_without_successful_test(self):
        cfg = s3_config()
        cfg.is_active = True
        with self.assertRaises(ValidationError):
            cfg.full_clean()

    def test_changing_connection_resets_test_and_deactivates(self):
        cfg = activate(s3_config())
        cfg = StorageConfig.objects.get(pk=cfg.pk)
        cfg.bucket_name = "other"
        cfg.save()
        cfg.refresh_from_db()
        self.assertFalse(cfg.is_active)
        self.assertIsNone(cfg.last_test_ok)

    def test_editing_non_connection_field_keeps_active(self):
        cfg = activate(s3_config())
        cfg = StorageConfig.objects.get(pk=cfg.pk)
        cfg.signed_url_expire_seconds = 100
        cfg.save()
        cfg.refresh_from_db()
        self.assertTrue(cfg.is_active)

    def test_public_base_url_scheme_stripped(self):
        cfg = s3_config(public_base_url="https://cdn.example.test/")
        cfg.full_clean()
        self.assertEqual(cfg.public_base_url, "cdn.example.test")

    def test_s3_backend_is_built_from_config(self):
        cfg = s3_config(public_base_url="cdn.example.test", signed_urls=False)
        st = storage_for(cfg)
        self.assertEqual(st.bucket_name, "bkt")
        self.assertEqual(st.endpoint_url, "https://s3.example.test")
        self.assertEqual(st.location, "pitman")
        self.assertEqual(st.custom_domain, "cdn.example.test")
        self.assertIn("cdn.example.test", st.url("dogs/1/a.jpg"))

    def test_test_connection_records_failure_and_success(self):
        cfg = s3_config()
        with mock.patch("apps.filestore.services.build_s3_storage", side_effect=RuntimeError("boom")):
            ok, msg = test_connection(cfg)
        cfg.refresh_from_db()
        self.assertFalse(ok)
        self.assertFalse(cfg.last_test_ok)
        self.assertIn("boom", cfg.last_test_message)

        fake = mock.MagicMock()
        fake.save.return_value = ".healthcheck/x.txt"
        fake.exists.return_value = True
        with mock.patch("apps.filestore.services.build_s3_storage", return_value=fake):
            ok, _ = test_connection(cfg)
        cfg.refresh_from_db()
        self.assertTrue(ok)
        self.assertTrue(cfg.last_test_ok)
        fake.delete.assert_called_once()

    def test_dynamic_storage_follows_active_config(self):
        with mock.patch("apps.filestore.storage.storage_for") as sf:
            get_media_storage().exists("x")
            sf.assert_called_with(None)
            cfg = activate(s3_config())
            get_media_storage().exists("x")
            self.assertEqual(sf.call_args[0][0].pk, cfg.pk)


class LocalUploadTests(TestCase):
    """بدون S3 فعال: آپلود روی MEDIA_ROOT (حالت توسعه)."""

    def setUp(self):
        self.dog = make_dog("D", "M")

    def tearDown(self):
        for m in DogMedia.objects.all():
            m.delete()

    def test_upload_goes_to_local_media_root(self):
        f = SimpleUploadedFile("pic.PNG", PNG, content_type="image/png")
        (m,) = create_media_batch(self.dog, files=[f])
        self.assertIsNone(m.storage_config)
        self.assertTrue(m.is_cover)  # اولین عکس = عکس اصلی
        from django.conf import settings

        self.assertTrue(os.path.exists(os.path.join(settings.MEDIA_ROOT, m.file.name)))
        self.assertTrue(m.file.name.startswith(f"dogs/{self.dog.pk}/"))
        self.assertTrue(m.file.name.endswith(".png"))
        self.assertTrue(m.display_url.endswith(m.file.name))

    def test_delete_removes_file(self):
        from django.conf import settings

        (m,) = create_media_batch(self.dog, files=[SimpleUploadedFile("a.jpg", PNG)])
        path = os.path.join(settings.MEDIA_ROOT, m.file.name)
        self.assertTrue(os.path.exists(path))
        m.delete()
        self.assertFalse(os.path.exists(path))

    def test_batch_is_all_or_nothing(self):
        good = SimpleUploadedFile("a.jpg", PNG)
        bad = SimpleUploadedFile("evil.exe", b"MZ")
        with self.assertRaises(ValidationError) as cm:
            create_media_batch(self.dog, files=[good, bad])
        self.assertIn("evil.exe", " ".join(cm.exception.messages))
        self.assertEqual(self.dog.media.count(), 0)

    @override_settings(MEDIA_MAX_IMAGE_MB=0)
    def test_size_limit(self):
        with self.assertRaises(ValidationError):
            create_media_batch(self.dog, files=[SimpleUploadedFile("a.jpg", PNG)])

    def test_links_and_kind_guess(self):
        objs = create_media_batch(self.dog, links=["https://x.test/a.jpg", "https://x.test/v.mp4", "https://www.aparat.com/v/abc"])
        self.assertEqual([o.kind for o in objs], ["photo", "video", "video"])
        self.assertFalse(objs[0].is_uploaded)

    def test_file_and_url_together_rejected(self):
        m = DogMedia(dog=self.dog, url="https://x.test/a.jpg", file=SimpleUploadedFile("a.jpg", PNG))
        with self.assertRaises(ValidationError):
            m.full_clean(exclude=["dog"])

    def test_replacing_file_deletes_old_one(self):
        from django.conf import settings

        (m,) = create_media_batch(self.dog, files=[SimpleUploadedFile("a.jpg", PNG)])
        old = os.path.join(settings.MEDIA_ROOT, m.file.name)
        m.file = SimpleUploadedFile("b.jpg", PNG)
        m.save()
        self.assertFalse(os.path.exists(old))
        self.assertTrue(os.path.exists(os.path.join(settings.MEDIA_ROOT, m.file.name)))


class SwitchingBackendTests(TestCase):
    """فایل قدیمی بعد از فعال‌شدن S3 همچنان لینک محلی خودش را دارد."""

    def test_old_local_file_keeps_local_url_after_s3_activation(self):
        dog = make_dog("D", "M")
        (old,) = create_media_batch(dog, files=[SimpleUploadedFile("a.jpg", PNG)])
        self.assertIsNone(old.storage_config)

        cfg = activate(s3_config(public_base_url="cdn.example.test"))
        old.refresh_from_db()
        self.assertTrue(old.display_url.startswith("media/") or old.display_url.startswith("/media/"))

        # آپلود جدید: روی S3 (با mock ذخیره)، و storage_config ثبت می‌شود
        fake = mock.MagicMock()
        fake.save.side_effect = lambda name, content, max_length=None: name
        fake.url.side_effect = lambda name: f"https://cdn.example.test/pitman/{name}"
        with mock.patch("apps.filestore.storage.storage_for", return_value=fake):
            (new,) = create_media_batch(dog, files=[SimpleUploadedFile("b.jpg", PNG)])
        new.refresh_from_db()
        self.assertEqual(new.storage_config_id, cfg.pk)
        fake.save.assert_called_once()
        with mock.patch("apps.pedigree.models.media.storage_for", return_value=fake):
            self.assertTrue(new.display_url.startswith("https://cdn.example.test/"))
        old.delete()

    def test_active_config_in_use_cannot_be_deleted(self):
        from django.db.models import ProtectedError

        dog = make_dog("D", "M")
        cfg = activate(s3_config())
        fake = mock.MagicMock()
        fake.save.side_effect = lambda name, content, max_length=None: name
        with mock.patch("apps.filestore.storage.storage_for", return_value=fake):
            create_media_batch(dog, files=[SimpleUploadedFile("b.jpg", PNG)])
        with self.assertRaises(ProtectedError):
            cfg.delete()


class UploadViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_pedigree", verbosity=0)
        cls.editor = User.objects.create_user("e", password="pw", role="editor")
        cls.viewer = User.objects.create_user("v", password="pw", role="viewer")

    def test_viewer_cannot_open_upload_page(self):
        dog = make_dog("D", "M")
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(reverse("pedigree:media_upload", args=[dog.pk])).status_code, 403)

    def test_multi_file_upload_through_view(self):
        dog = make_dog("D", "M")
        self.client.force_login(self.editor)
        url = reverse("pedigree:media_upload", args=[dog.pk])
        self.assertContains(self.client.get(url), "سرور اصلی (محلی)")
        r = self.client.post(url, {
            "files": [SimpleUploadedFile("a.jpg", PNG), SimpleUploadedFile("b.webp", PNG)],
            "links": "https://x.test/v.mp4",
            "caption": "تست",
        })
        self.assertEqual(r.status_code, 302, getattr(r, "context", None) and r.context["form"].errors)
        self.assertEqual(dog.media.count(), 3)
        self.assertEqual(dog.media.filter(is_cover=True).count(), 1)
        page = self.client.get(dog.get_absolute_url())
        self.assertEqual(page.status_code, 200)
        for m in dog.media.all():
            m.delete()

    def test_view_shows_form_error_for_bad_file(self):
        dog = make_dog("D", "M")
        self.client.force_login(self.editor)
        r = self.client.post(reverse("pedigree:media_upload", args=[dog.pk]),
                             {"files": [SimpleUploadedFile("x.exe", b"MZ")]})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "x.exe")
        self.assertEqual(dog.media.count(), 0)

    def test_requires_file_or_link(self):
        dog = make_dog("D", "M")
        self.client.force_login(self.editor)
        r = self.client.post(reverse("pedigree:media_upload", args=[dog.pk]), {})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "حداقل یک فایل")

    def test_s3_failure_is_shown_not_500(self):
        dog = make_dog("D", "M")
        activate(s3_config())
        self.client.force_login(self.editor)
        fake = mock.MagicMock()
        fake.save.side_effect = ConnectionError("down")
        with mock.patch("apps.filestore.storage.storage_for", return_value=fake):
            r = self.client.post(reverse("pedigree:media_upload", args=[dog.pk]),
                                 {"files": [SimpleUploadedFile("a.jpg", PNG)]})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "ناموفق")
        self.assertEqual(dog.media.count(), 0)
