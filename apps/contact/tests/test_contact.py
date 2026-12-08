from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.contact import services
from apps.contact.models import ContactMessage
from apps.pedigree.tests.factories import make_dog


def msg(**kw):
    data = dict(name="علی", phone="0912", message="سلام، قیمت توله؟")
    data.update(kw)
    return ContactMessage.objects.create(**data)


class ModelAndServiceTests(TestCase):
    def test_phone_or_email_required(self):
        with self.assertRaises(ValidationError):
            ContactMessage(name="x", message="y").full_clean()
        ContactMessage(name="x", message="y", email="a@b.co").full_clean()

    def test_create_message_validates_and_strips(self):
        m = services.create_message(name="  علی ", phone=" 0912 ", message="  متن ")
        self.assertEqual((m.name, m.phone, m.message), ("علی", "0912", "متن"))
        self.assertFalse(m.is_read)
        with self.assertRaises(ValidationError):
            services.create_message(name="x", message="y")

    def test_dog_button_only_when_enabled_in_panel(self):
        dog = make_dog("Puppy", "M", role="puppy_for_sale")
        with self.assertRaises(ValidationError):  # دکمه هنوز فعال نشده
            services.create_message(name="x", phone="1", message="y", dog=dog,
                                    source=ContactMessage.Source.DOG_BUTTON)
        dog.contact_button_enabled = True
        dog.save()
        m = services.create_message(name="x", phone="1", message="y", dog=dog, source=ContactMessage.Source.DOG_BUTTON)
        self.assertEqual(m.dog, dog)
        dog.contact_button_enabled = False
        dog.save()
        with self.assertRaises(ValidationError):
            services.create_message(name="x", phone="1", message="y", dog=dog)

    def test_mark_actions(self):
        m = msg()
        user = User.objects.create_user("e", password="pw", role="editor")
        services.mark(m, "handled", user)
        m.refresh_from_db()
        self.assertTrue(m.is_read and m.is_handled)
        self.assertEqual(m.handled_by, user)
        self.assertIsNotNone(m.handled_at)
        services.mark(m, "reopen")
        m.refresh_from_db()
        self.assertFalse(m.is_handled)
        services.mark(m, "unread")
        m.refresh_from_db()
        self.assertFalse(m.is_read)
        with self.assertRaises(ValueError):
            services.mark(m, "nope")

    def test_unread_count(self):
        msg()
        m2 = msg(name="b")
        m2.is_read = True
        m2.save()
        self.assertEqual(services.unread_count(), 1)

    def test_dog_deleted_keeps_message(self):
        dog = make_dog("P", "M")
        m = msg(dog=dog)
        dog.delete()
        m.refresh_from_db()
        self.assertIsNone(m.dog)


class ViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.viewer = User.objects.create_user("v", password="pw", role="viewer")
        cls.editor = User.objects.create_user("e", password="pw", role="editor")
        cls.admin = User.objects.create_user("a", password="pw", role="admin")

    def test_viewer_cannot_see_messages(self):
        m = msg()
        self.client.force_login(self.viewer)
        for url in (reverse("contact:message_list"), m.get_absolute_url()):
            self.assertEqual(self.client.get(url).status_code, 403)
        self.assertNotContains(self.client.get(reverse("core:dashboard")), 'href="/panel/messages/"')

    def test_list_filter_and_search(self):
        a = msg(name="رضا", message="درباره واکسن")
        b = msg(name="مینا", message="درباره تغذیه")
        b.is_read = True
        b.is_handled = True
        b.save()
        self.client.force_login(self.editor)
        r = self.client.get(reverse("contact:message_list"), {"status": "unread"})
        self.assertEqual([m.pk for m in r.context["items"]], [a.pk])
        r = self.client.get(reverse("contact:message_list"), {"status": "handled"})
        self.assertEqual([m.pk for m in r.context["items"]], [b.pk])
        r = self.client.get(reverse("contact:message_list"), {"q": "تغذیه"})
        self.assertEqual([m.pk for m in r.context["items"]], [b.pk])

    def test_opening_marks_read_and_nav_badge_updates(self):
        m = msg()
        self.client.force_login(self.editor)
        page = self.client.get(reverse("core:dashboard"))
        self.assertEqual([i["badge"] for i in page.context["nav_items"] if i["url"] == "/panel/messages/"], [1])
        self.assertEqual(self.client.get(m.get_absolute_url()).status_code, 200)
        m.refresh_from_db()
        self.assertTrue(m.is_read)
        page = self.client.get(reverse("core:dashboard"))
        self.assertEqual([i["badge"] for i in page.context["nav_items"] if i["url"] == "/panel/messages/"], [0])

    def test_actions_and_note(self):
        m = msg()
        self.client.force_login(self.editor)
        url = reverse("contact:message_action", args=[m.pk])
        self.client.post(url, {"action": "handled"})
        m.refresh_from_db()
        self.assertTrue(m.is_handled)
        self.client.post(url, {"note": "1", "internal_note": "زنگ زدم"})
        m.refresh_from_db()
        self.assertEqual(m.internal_note, "زنگ زدم")
        r = self.client.post(url, {"action": "hack"}, follow=True)
        self.assertContains(r, "نامعتبر")
        self.assertEqual(self.client.get(url).status_code, 405)

    def test_delete_admin_only(self):
        m = msg()
        self.client.force_login(self.editor)
        self.assertEqual(self.client.post(reverse("contact:message_delete", args=[m.pk])).status_code, 403)
        self.client.force_login(self.admin)
        self.client.post(reverse("contact:message_delete", args=[m.pk]))
        self.assertFalse(ContactMessage.objects.exists())

    def test_dashboard_widgets(self):
        msg(name="خریدار")
        self.client.force_login(self.editor)
        page = self.client.get(reverse("core:dashboard"))
        self.assertContains(page, "پیام خوانده‌نشده")
        self.assertContains(page, "خریدار")
