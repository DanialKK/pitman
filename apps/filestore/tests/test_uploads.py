import mimetypes
import shutil
import tempfile
from unittest import mock

from django.core.exceptions import ValidationError
from django.core.files.storage import FileSystemStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import User
from apps.blog import services as blog_services
from apps.blog.models import Media
from apps.core.models import HomeCard, KennelSettings, Sponsor
from apps.filestore import validation
from apps.filestore.models import StorageConfig
from apps.filestore.services import active_label
from apps.pedigree.models import DogMedia
from apps.pedigree.tests.factories import make_dog

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64
GOOD_SVG = (b'<?xml version="1.0" encoding="UTF-8"?>'
            b'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 10 10">'
            b'<defs><linearGradient id="g"><stop offset="0" stop-color="#000"/></linearGradient></defs>'
            b'<rect width="10" height="10" fill="url(#g)" style="stroke:#fff"/><use xlink:href="#g"/></svg>')


def svg(body: str) -> bytes:
    return f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">{body}</svg>'.encode()


def upload(name, data, ctype="image/png"):
    return SimpleUploadedFile(name, data, content_type=ctype)


class FakeS3(FileSystemStorage):
    """Stands in for S3Storage: stores in a temp dir, builds URLs on a CDN host."""


class UploadRuleTests(TestCase):
    def setUp(self):
        self.cdn_dir = tempfile.mkdtemp(prefix="fake-s3-")
        self.addCleanup(shutil.rmtree, self.cdn_dir, ignore_errors=True)

    def activate_s3(self):
        cfg = StorageConfig.objects.create(name="arvan", bucket_name="b", access_key_id="a", secret_access_key="s")
        StorageConfig.objects.filter(pk=cfg.pk).update(last_test_ok=True)
        cfg.refresh_from_db()
        cfg.is_active = True
        cfg.save()
        fake = FakeS3(location=self.cdn_dir, base_url="https://cdn.test/")
        patcher = mock.patch("apps.filestore.services.build_s3_storage", return_value=fake)
        patcher.start()
        self.addCleanup(patcher.stop)
        from apps.filestore import services

        services._cache.clear()
        self.addCleanup(services._cache.clear)
        return cfg

    # ---- without S3: server (MEDIA_ROOT), URL under MEDIA_URL
    def test_without_s3_every_upload_goes_to_the_server(self):
        self.assertEqual(active_label(), "سرور اصلی (محلی)")
        sp = Sponsor.objects.create(image=upload("a.png", PNG))
        card = HomeCard.objects.create(title="t", text="x", image=upload("c.png", PNG))
        media = blog_services.create_media(upload("m.png", PNG))
        dog = make_dog("Rex", "M")
        dm = DogMedia(dog=dog, kind="photo", file=upload("d.png", PNG))
        dm.full_clean()
        dm.save()
        from django.conf import settings

        for url in (sp.display_image, card.display_image, media.display_url, dm.display_url):
            self.assertTrue(url.startswith(settings.MEDIA_URL), url)
        for obj in (sp, card, media, dm):
            self.assertIsNone(obj.storage_config)

    # ---- with an active StorageConfig: S3 stores the file and the URL comes from it
    def test_with_active_s3_files_and_urls_come_from_s3(self):
        cfg = self.activate_s3()
        self.assertEqual(active_label(), "S3: arvan")
        sp = Sponsor.objects.create(image=upload("a.png", PNG))
        card = HomeCard.objects.create(title="t", text="x", image=upload("c.png", PNG))
        media = blog_services.create_media(upload("m.png", PNG))
        dog = make_dog("Rex", "M")
        dm = DogMedia(dog=dog, kind="photo", file=upload("d.png", PNG))
        dm.full_clean()
        dm.save()
        for obj, url in ((sp, sp.display_image), (card, card.display_image), (media, media.display_url), (dm, dm.display_url)):
            obj.refresh_from_db()
            self.assertEqual(obj.storage_config_id, cfg.pk)
            self.assertTrue(url.startswith("https://cdn.test/"), url)
        import os

        self.assertTrue(os.path.exists(os.path.join(self.cdn_dir, sp.image.name)))
        from django.conf import settings

        self.assertFalse(os.path.exists(os.path.join(settings.MEDIA_ROOT, sp.image.name)))

    def test_old_files_keep_their_backend_after_s3_is_activated(self):
        sp = Sponsor.objects.create(image=upload("a.png", PNG))  # saved locally
        self.activate_s3()
        sp.refresh_from_db()
        self.assertTrue(sp.display_image.startswith("/media/") or "media" in sp.display_image)
        self.assertNotIn("cdn.test", sp.display_image)

    def test_kennel_images_use_the_media_library_url(self):
        self.activate_s3()
        m = blog_services.create_media(upload("logo.png", PNG))
        ks = KennelSettings.load()
        ks.logo_image = ks.title_graphic = ks.about_image = ks.hero_image_desktop = m
        ks.save()
        for url in (ks.logo_src, ks.title_graphic_src, ks.about_image_src, ks.hero_desktop_url):
            self.assertTrue(url.startswith("https://cdn.test/"), url)

    # ---- SVG
    def test_good_svg_is_accepted_everywhere_it_is_allowed(self):
        sp = Sponsor(image=upload("l.svg", GOOD_SVG, "image/svg+xml"))
        sp.full_clean()
        sp.save()
        card = HomeCard(title="t", text="x", image=upload("c.svg", GOOD_SVG, "image/svg+xml"))
        card.full_clean()
        media = blog_services.create_media(upload("logo.svg", GOOD_SVG, "image/svg+xml"))
        self.assertEqual(media.mime_type, "image/svg+xml")
        self.assertEqual(media.kind, "image")
        self.assertTrue(media.display_url.endswith(".svg"))
        self.assertEqual(mimetypes.guess_type(media.display_url)[0], "image/svg+xml")

    def test_svg_is_not_allowed_for_dog_photos(self):
        dm = DogMedia(dog=make_dog("Rex", "M"), kind="photo", file=upload("d.svg", GOOD_SVG, "image/svg+xml"))
        with self.assertRaises(ValidationError):
            dm.full_clean()

    def test_malicious_svgs_are_rejected_with_persian_errors(self):
        bad = {
            "script": svg("<script>alert(1)</script>"),
            "onload": b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"></svg>',
            "onclick": svg('<rect onclick="x()" width="1" height="1"/>'),
            "javascript": svg('<a xlink:href="javascript:alert(1)"><rect/></a>'),
            "javascript-spaced": svg('<a href=" java\tscript:alert(1)"><rect/></a>'),
            "foreignObject": svg("<foreignObject><div>hi</div></foreignObject>"),
            "external-href": svg('<image href="https://evil.test/x.png"/>'),
            "external-xlink": svg('<use xlink:href="http://evil.test/a.svg#x"/>'),
            "external-css": svg('<rect style="fill:url(https://evil.test/a)"/>'),
            "css-import": svg("<style>@import 'https://evil.test/a.css';</style>"),
            "entity": b'<?xml version="1.0"?><!DOCTYPE svg [<!ENTITY x "boom">]><svg xmlns="http://www.w3.org/2000/svg">&x;</svg>',
            "stylesheet-pi": b'<?xml-stylesheet href="https://evil.test/a.css"?><svg xmlns="http://www.w3.org/2000/svg"/>',
            "animate-href": svg('<a><set attributeName="href" to="x"/></a>'),
            "not-svg-root": b'<?xml version="1.0"?><html xmlns="http://www.w3.org/1999/xhtml"/>',
            "broken": b"<svg><rect",
        }
        for name, data in bad.items():
            with self.assertRaises(ValidationError, msg=name) as cm:
                validation.validate_svg(data)
            self.assertTrue(any("SVG" in m for m in cm.exception.messages), name)
            with self.assertRaises(ValidationError, msg=name):
                blog_services.create_media(upload("x.svg", data, "image/svg+xml"))
            sp = Sponsor(image=upload("x.svg", data, "image/svg+xml"))
            with self.assertRaises(ValidationError, msg=name):
                sp.full_clean()
        self.assertEqual(Media.objects.count(), 0)
        self.assertEqual(Sponsor.objects.count(), 0)

    def test_internal_and_data_image_references_are_fine(self):
        validation.validate_svg(svg('<image href="data:image/png;base64,AAAA"/><use href="#a"/><rect fill="url(#a)"/>'))

    def test_one_shared_image_ext_list(self):
        from apps.blog.models import media as blog_media
        from apps.core import models as core_models
        from apps.pedigree.models import media as pedigree_media

        self.assertIn(".svg", validation.IMAGE_EXT)
        self.assertIs(blog_media.IMAGE_EXT, validation.IMAGE_EXT)
        self.assertFalse(hasattr(core_models, "IMAGE_EXT"))
        self.assertEqual(pedigree_media.IMAGE_EXT, validation.RASTER_IMAGE_EXT)
        self.assertNotIn(".svg", pedigree_media.IMAGE_EXT)

    def test_svg_is_always_rendered_through_img_or_css_background(self):
        m = blog_services.create_media(upload("logo.svg", GOOD_SVG, "image/svg+xml"))
        ks = KennelSettings.load()
        ks.name, ks.logo_image, ks.about_image, ks.full_description = "پیت من", m, m, "متن"
        ks.save()
        Sponsor.objects.create(image=upload("s.svg", GOOD_SVG, "image/svg+xml"))
        html = self.client.get(reverse("site:home")).content.decode()
        self.assertNotIn("<svg xmlns=\"http://www.w3.org/2000/svg\" xmlns:xlink", html)  # never inlined
        self.assertIn(f'<img src="{m.display_url}"', html)
        self.assertIn(f"background-image:url('{m.display_url}')", html)

    def test_upload_forms_show_the_storage_label(self):
        admin = User.objects.create_user("adm", password="pw", role="admin")
        self.client.force_login(admin)
        dog = make_dog("Rex", "M")
        urls = [reverse("blog:media_upload"), reverse("pedigree:media_upload", args=[dog.pk]),
                reverse("core:sponsor_create")]
        for url in urls:
            self.assertContains(self.client.get(url), "سرور اصلی (محلی)")
        self.activate_s3()
        for url in urls:
            self.assertContains(self.client.get(url), "S3: arvan")
