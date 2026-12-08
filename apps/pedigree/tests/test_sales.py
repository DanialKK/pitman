import datetime as dt

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.pedigree.models import Dog, DogOwnership, Person

from .factories import make_dog


class SaleFlagTests(TestCase):
    def test_puppy_for_sale_role_sets_for_sale(self):
        d = make_dog("P", "M", role="puppy_for_sale")
        self.assertTrue(d.for_sale and d.is_for_sale)

    def test_puppy_not_for_sale_never_for_sale(self):
        d = make_dog("P", "M", role="puppy_not_for_sale", for_sale=True)
        self.assertFalse(d.for_sale)
        d.for_sale = True
        with self.assertRaises(ValidationError) as cm:
            d.full_clean()
        self.assertIn("for_sale", cm.exception.message_dict)

    def test_breeder_can_be_for_sale(self):
        d = make_dog("B", "F", role="breeder_ready", for_sale=True, contact_button_enabled=True)
        self.assertTrue(d.show_contact_button)

    def test_contact_button_requires_for_sale(self):
        d = Dog(name="x", sex="M", contact_button_enabled=True)
        with self.assertRaises(ValidationError) as cm:
            d.full_clean()
        self.assertIn("contact_button_enabled", cm.exception.message_dict)
        saved = make_dog("y", "M", contact_button_enabled=True)  # save مستقیم هم ناسازگاری را اصلاح می‌کند
        self.assertFalse(saved.contact_button_enabled)

    def test_only_dogs_in_kennel_can_be_for_sale(self):
        d = Dog(name="x", sex="M", for_sale=True, status="sold")
        with self.assertRaises(ValidationError):
            d.full_clean()
        deceased = make_dog("z", "M", for_sale=True, status="deceased")
        self.assertFalse(deceased.for_sale)

    def test_selling_clears_flags(self):
        d = make_dog("P", "M", role="puppy_for_sale", contact_button_enabled=True)
        self.assertTrue(d.show_contact_button)
        person = Person.objects.create(full_name="خریدار")
        DogOwnership.objects.create(dog=d, person=person, kind="sold", from_date=dt.date(2026, 1, 1))
        d.refresh_from_db()
        self.assertEqual(d.status, "sold")
        self.assertFalse(d.for_sale)
        self.assertFalse(d.contact_button_enabled)
        self.assertFalse(d.show_contact_button)
        self.assertEqual(Dog.objects.for_sale().count(), 0)

    def test_queryset_for_sale(self):
        make_dog("a", "M", for_sale=True)
        make_dog("b", "M")
        self.assertEqual([d.name for d in Dog.objects.for_sale()], ["a"])


class SalesViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.viewer = User.objects.create_user("v", password="pw", role="viewer")
        cls.editor = User.objects.create_user("e", password="pw", role="editor")

    def test_sales_page_groups_puppies_and_breeders(self):
        make_dog("Pup", "M", role="puppy_for_sale")
        make_dog("Brd", "F", role="breeder_ready", for_sale=True, contact_button_enabled=True)
        make_dog("NotSale", "M", role="breeder_ready")
        self.client.force_login(self.viewer)
        r = self.client.get(reverse("pedigree:sales_list"))
        self.assertEqual([d.name for d in r.context["puppies"]], ["Pup"])
        self.assertEqual([d.name for d in r.context["breeders"]], ["Brd"])
        self.assertEqual(r.context["contact_on"], 1)
        self.assertContains(self.client.get(reverse("core:dashboard")), 'href="/panel/sales/"')

    def test_toggle_contact_button(self):
        d = make_dog("P", "M", role="puppy_for_sale")
        url = reverse("pedigree:dog_toggle", args=[d.pk, "contact_button_enabled"])
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.post(url).status_code, 403)
        self.client.force_login(self.editor)
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.post(url)
        d.refresh_from_db()
        self.assertTrue(d.contact_button_enabled)
        self.client.post(url)
        d.refresh_from_db()
        self.assertFalse(d.contact_button_enabled)

    def test_contact_toggle_refused_when_not_for_sale(self):
        d = make_dog("N", "M")
        self.client.force_login(self.editor)
        r = self.client.post(reverse("pedigree:dog_toggle", args=[d.pk, "contact_button_enabled"]), follow=True)
        self.assertContains(r, "فقط برای سگ قابل فروش")
        d.refresh_from_db()
        self.assertFalse(d.contact_button_enabled)

    def test_toggle_for_sale_rules(self):
        self.client.force_login(self.editor)
        breeder = make_dog("B", "F", role="breeder_ready")
        url = reverse("pedigree:dog_toggle", args=[breeder.pk, "for_sale"])
        self.client.post(url)
        breeder.refresh_from_db()
        self.assertTrue(breeder.for_sale)
        self.client.post(reverse("pedigree:dog_toggle", args=[breeder.pk, "contact_button_enabled"]))
        self.client.post(url)  # برداشتن از فروش، دکمه را هم خاموش می‌کند
        breeder.refresh_from_db()
        self.assertFalse(breeder.for_sale or breeder.contact_button_enabled)
        puppy = make_dog("P", "M", role="puppy_for_sale")
        r = self.client.post(reverse("pedigree:dog_toggle", args=[puppy.pk, "for_sale"]), follow=True)
        self.assertContains(r, "کاربری")
        puppy.refresh_from_db()
        self.assertTrue(puppy.for_sale)
        no_sale = make_dog("NS", "M", role="puppy_not_for_sale")
        self.client.post(reverse("pedigree:dog_toggle", args=[no_sale.pk, "for_sale"]))
        no_sale.refresh_from_db()
        self.assertFalse(no_sale.for_sale)
        sold = make_dog("S", "M", status="sold")
        self.client.post(reverse("pedigree:dog_toggle", args=[sold.pk, "for_sale"]))
        sold.refresh_from_db()
        self.assertFalse(sold.for_sale)

    def test_unknown_flag_404_and_safe_next(self):
        d = make_dog("P", "M", role="puppy_for_sale")
        self.client.force_login(self.editor)
        self.assertEqual(self.client.post(reverse("pedigree:dog_toggle", args=[d.pk, "is_public"])).status_code, 404)
        r = self.client.post(reverse("pedigree:dog_toggle", args=[d.pk, "contact_button_enabled"]), {"next": "https://evil.test/"})
        self.assertEqual(r["Location"], d.get_absolute_url())
        r = self.client.post(reverse("pedigree:dog_toggle", args=[d.pk, "contact_button_enabled"]), {"next": "/panel/sales/"})
        self.assertEqual(r["Location"], "/panel/sales/")

    def test_dog_form_and_filter_and_detail(self):
        self.client.force_login(self.editor)
        r = self.client.post(reverse("pedigree:dog_create"), {
            "name": "Brd", "sex": "F", "status": "in_kennel", "role": "breeder_ready",
            "for_sale": "on", "contact_button_enabled": "on", "country_of_origin": "ایران"})
        self.assertEqual(r.status_code, 302, r.context["form"].errors if r.context else "")
        dog = Dog.objects.get(name="Brd")
        self.assertTrue(dog.show_contact_button)
        r = self.client.post(reverse("pedigree:dog_create"), {
            "name": "Bad", "sex": "F", "status": "in_kennel", "contact_button_enabled": "on", "country_of_origin": "ایران"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Dog.objects.filter(name="Bad").exists())
        make_dog("Other", "M")
        r = self.client.get(reverse("pedigree:dog_list"), {"sale": "contact"})
        self.assertEqual([d.name for d in r.context["dogs"]], ["Brd"])
        r = self.client.get(reverse("pedigree:dog_list"), {"sale": "for_sale"})
        self.assertEqual([d.name for d in r.context["dogs"]], ["Brd"])
        page = self.client.get(dog.get_absolute_url())
        self.assertContains(page, "دکمهٔ تماس فعال")
        self.assertContains(page, "غیرفعال‌کردن دکمهٔ تماس")
