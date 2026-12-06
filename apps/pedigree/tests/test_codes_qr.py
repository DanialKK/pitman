import io
import re
from unittest import skipUnless
from xml.dom import minidom

from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import User
from apps.core.models import KennelSettings
from apps.pedigree.services import qr
from apps.pedigree.services.codes import ALPHABET, format_code, generate_unique_code, normalize_code

from .factories import make_dog

try:  # دیکدر واقعی QR؛ اگر نصب نباشد تست‌های «خوانده می‌شود» skip می‌شوند
    import zxingcpp
    from PIL import Image
except ImportError:  # pragma: no cover
    zxingcpp = None

try:
    import cairosvg
except (ImportError, OSError):  # pragma: no cover
    cairosvg = None

URL = "https://pitman.example.ir/track/K7M2QX4D/"


def decode(img):
    results = zxingcpp.read_barcodes(img)
    return results[0].text if results else None


class DogCodeTests(TestCase):
    def test_code_is_generated_unique_and_well_formed(self):
        dogs = [make_dog(sex="M") for _ in range(30)]
        codes = {d.code for d in dogs}
        self.assertEqual(len(codes), 30)
        for c in codes:
            self.assertRegex(c, r"^[A-Z0-9]{8}$")
            self.assertTrue(set(c) <= set(ALPHABET))

    def test_code_never_changes_on_save(self):
        d = make_dog(sex="F")
        first = d.code
        d.name = "عوض شد"
        d.save()
        d.refresh_from_db()
        self.assertEqual(d.code, first)

    def test_generator_retries_on_collision(self):
        seen = []

        def exists(code):
            seen.append(code)
            return len(seen) < 3

        self.assertEqual(len(generate_unique_code(exists)), 8)
        self.assertEqual(len(seen), 3)

    def test_format_and_normalize(self):
        self.assertEqual(format_code("K7M2QX4D"), "K7M2-QX4D")
        for raw in ("K7M2QX4D", "k7m2qx4d", " k7m2-qx4d ", "K7M2 QX4D", "K7M2_QX4D", "K7M2\u200c-QX4D"):
            self.assertEqual(normalize_code(raw), "K7M2QX4D", raw)

    def test_normalize_converts_persian_digits(self):
        self.assertEqual(normalize_code("۳۴۶۹-3469"), "34693469")

    def test_normalize_rejects_bad_input(self):
        for raw in ("", None, "K7M2QX4", "K7M2QX4DD", "K7M2QX40", "K7M2QXO1", "برنامه‌نویس", "../../etc"):
            self.assertIsNone(normalize_code(raw), raw)


class QRLabelSettingTests(TestCase):
    def test_default_label_and_validation(self):
        ks = KennelSettings.load()
        self.assertEqual(ks.qr_label, "PITMAN")
        for bad in ("پیت من", "PIT<MAN", "ABCDEFGHIJKLM"):
            ks.qr_label = bad
            with self.assertRaises(ValidationError, msg=bad):
                ks.full_clean()
        for good in ("PETCITY", "Pit Man", "PM-2", ""):
            ks.qr_label = good
            ks.full_clean()

    def test_label_editable_in_django_admin(self):
        KennelSettings.load()  # ردیف singleton (در استفادهٔ واقعی با اولین باز شدن سایت ساخته می‌شود)
        admin = User.objects.create_superuser("root", "root@example.com", "pw")
        self.client.force_login(admin)
        r = self.client.get(reverse("admin:core_kennelsettings_change", args=[1]))
        self.assertContains(r, 'name="qr_label"')


class QRServiceTests(TestCase):
    def test_label_box_is_small_centered_and_clear_of_finders(self):
        sym = qr.make_symbol(URL)
        lay = qr.plan_layout(sym, "PITMAN")
        self.assertTrue(lay.label)
        area = lay.box_w * lay.box_h / (lay.size ** 2)
        self.assertLess(area, 0.08)  # روی ECC سطح Q با فاصلهٔ امن
        self.assertEqual(lay.box_x * 2 + lay.box_w, lay.size)  # دقیقاً وسط
        self.assertEqual(lay.box_y * 2 + lay.box_h, lay.size)
        # جعبه به الگوهای موقعیت‌یاب (۸×۸ هر گوشه) نمی‌رسد
        for fx in (0, lay.size - 8):
            for fy in (0, lay.size - 8):
                overlap_x = lay.box_x < fx + 8 and fx < lay.box_x + lay.box_w
                overlap_y = lay.box_y < fy + 8 and fy < lay.box_y + lay.box_h
                self.assertFalse(overlap_x and overlap_y)
        self.assertGreaterEqual(lay.cap, qr.MIN_CAP)

    def test_label_is_cleaned_and_empty_means_none(self):
        sym = qr.make_symbol(URL)
        self.assertEqual(qr.plan_layout(sym, "  pit   man ").label, "PIT MAN" if not qr.plan_layout(sym, "pit man").dropped else "")
        self.assertEqual(qr.plan_layout(sym, "").label, "")
        self.assertFalse(qr.plan_layout(sym, "").dropped)

    def test_unreadable_label_is_dropped_not_squeezed(self):
        lay = qr.plan_layout(qr.make_symbol(URL), "ABCDEFGHIJKL")
        self.assertTrue(lay.dropped)
        self.assertEqual(lay.label, "")

    def test_label_dropped_when_url_is_so_long_that_center_has_alignment_pattern(self):
        long_url = "https://" + "a" * 70 + ".example.com/track/K7M2QX4D/"
        sym = qr.make_symbol(long_url)
        self.assertGreater(sym.version, qr.MAX_LABEL_VERSION)
        self.assertTrue(qr.plan_layout(sym, "PITMAN").dropped)

    def test_svg_is_valid_xml_and_png_is_png(self):
        minidom.parseString(qr.render_svg(URL, "PITMAN"))
        self.assertEqual(qr.render_png(URL, "PITMAN")[:8], b"\x89PNG\r\n\x1a\n")

    def test_svg_has_no_text_dependency_on_fonts(self):
        self.assertNotIn("<text", qr.render_svg(URL, "PITMAN"))

    @skipUnless(zxingcpp, "zxing-cpp نصب نیست")
    def test_png_decodes_at_full_and_small_sizes_with_and_without_label(self):
        for label in ("", "PITMAN", "PETCITY"):
            base = Image.open(io.BytesIO(qr.render_png(URL, label))).convert("L")
            for px in (400, 200, 120, 90):  # ۹۰ پیکسل ≈ ۲ پیکسل برای هر ماژول
                img = base.resize((px, px), Image.LANCZOS)
                self.assertEqual(decode(img), URL, f"label={label!r} px={px}")
            rotated = base.resize((160, 160), Image.LANCZOS).rotate(20, expand=True, fillcolor=255)
            self.assertEqual(decode(rotated), URL, f"label={label!r} rotated")

    @skipUnless(zxingcpp and cairosvg, "zxing-cpp یا cairosvg نصب نیست")
    def test_svg_decodes_at_small_size(self):
        for label in ("", "PITMAN"):
            png = cairosvg.svg2png(bytestring=qr.render_svg(URL, label).encode(),
                                   output_width=120, output_height=120, background_color="white")
            self.assertEqual(decode(Image.open(io.BytesIO(png)).convert("L")), URL, label)

    @override_settings(PUBLIC_BASE_URL="https://pitman.ir")
    def test_qr_url_uses_configured_base(self):
        d = make_dog(sex="M")
        self.assertEqual(qr.dog_qr_url(d), f"https://pitman.ir/track/{d.code}/")

    @override_settings(PUBLIC_BASE_URL="")
    def test_qr_url_falls_back_to_request_host(self):
        d = make_dog(sex="M")
        request = self.client.get("/").wsgi_request
        self.assertEqual(qr.dog_qr_url(d, request), f"http://testserver/track/{d.code}/")


class PanelQRViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.viewer = User.objects.create_user("v", "v@example.com", "pw", role="viewer")
        cls.dog = make_dog("Rex", "M", is_public=True)

    def test_login_required(self):
        for name, args in (("pedigree:dog_qr", [self.dog.pk]), ("pedigree:dog_qr_image", [self.dog.pk, "png"])):
            r = self.client.get(reverse(name, args=args))
            self.assertEqual(r.status_code, 302)
            self.assertIn("/accounts/login/", r["Location"])

    def test_page_shows_code_images_and_downloads(self):
        self.client.force_login(self.viewer)
        r = self.client.get(reverse("pedigree:dog_qr", args=[self.dog.pk]))
        self.assertContains(r, self.dog.display_code)
        self.assertContains(r, reverse("pedigree:dog_qr_image", args=[self.dog.pk, "svg"]))
        self.assertContains(r, "دانلود PNG")
        self.assertNotContains(r, "هنوز «نمایش عمومی» نیست")

    def test_page_warns_when_dog_is_not_public(self):
        hidden = make_dog("Hid", "F")
        self.client.force_login(self.viewer)
        r = self.client.get(reverse("pedigree:dog_qr", args=[hidden.pk]))
        self.assertContains(r, "هنوز «نمایش عمومی» نیست")

    def test_png_and_svg_download_headers(self):
        self.client.force_login(self.viewer)
        for fmt, ctype in (("png", "image/png"), ("svg", "image/svg+xml")):
            r = self.client.get(reverse("pedigree:dog_qr_image", args=[self.dog.pk, fmt]) + "?download=1")
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r["Content-Type"], ctype)
            self.assertIn(f'{self.dog.code}-qr.{fmt}', r["Content-Disposition"])
        inline = self.client.get(reverse("pedigree:dog_qr_image", args=[self.dog.pk, "png"]))
        self.assertNotIn("Content-Disposition", inline)

    def test_unknown_format_or_dog_is_404(self):
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(reverse("pedigree:dog_qr_image", args=[self.dog.pk, "gif"])).status_code, 404)
        self.assertEqual(self.client.get(reverse("pedigree:dog_qr_image", args=[99999, "png"])).status_code, 404)
        self.assertEqual(self.client.get(reverse("pedigree:dog_qr", args=[99999])).status_code, 404)

    @skipUnless(zxingcpp, "zxing-cpp نصب نیست")
    def test_downloaded_png_scans_to_the_public_profile_url(self):
        self.client.force_login(self.viewer)
        r = self.client.get(reverse("pedigree:dog_qr_image", args=[self.dog.pk, "png"]))
        text = decode(Image.open(io.BytesIO(r.content)).convert("L"))
        self.assertEqual(text, f"http://testserver/track/{self.dog.code}/")
        # و همان آدرس واقعاً به پروفایل عمومی می‌رسد
        page = self.client.get(re.sub(r"^http://testserver", "", text), follow=True)
        self.assertEqual(page.redirect_chain[-1][0], reverse("site:dog_detail", args=[self.dog.slug]))
        self.assertContains(page, "Rex")

    def test_label_change_in_settings_changes_qr(self):
        self.client.force_login(self.viewer)
        url = reverse("pedigree:dog_qr_image", args=[self.dog.pk, "svg"])
        with_label = self.client.get(url).content
        ks = KennelSettings.load()
        ks.qr_label = ""
        ks.save()
        self.assertNotEqual(with_label, self.client.get(url).content)

    def test_dog_detail_links_to_qr_and_shows_code(self):
        self.client.force_login(self.viewer)
        r = self.client.get(self.dog.get_absolute_url())
        self.assertContains(r, reverse("pedigree:dog_qr", args=[self.dog.pk]))
        self.assertContains(r, self.dog.display_code)

    def test_is_public_is_in_dog_form_and_code_is_not_editable(self):
        from apps.pedigree.forms import DogForm

        self.assertIn("is_public", DogForm().fields)
        self.assertNotIn("code", DogForm().fields)
