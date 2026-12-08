from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.pedigree.models import Breed, Dog, DogMedia, HealthRecord, HealthTestType, Litter, Variety

from .factories import make_dog


class BaseViewTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_pedigree", verbosity=0)
        cls.viewer = User.objects.create_user("v", password="pw", role="viewer")
        cls.editor = User.objects.create_user("e", password="pw", role="editor")
        cls.admin = User.objects.create_user("a", password="pw", role="admin")


class AccessTests(BaseViewTest):
    def test_login_required(self):
        r = self.client.get(reverse("pedigree:dog_list"))
        self.assertEqual(r.status_code, 302)
        self.assertIn("/panel/login/", r.url)

    def test_viewer_cannot_create(self):
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(reverse("pedigree:dog_list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("pedigree:dog_create")).status_code, 403)

    def test_only_admin_manages_lookups(self):
        self.client.force_login(self.editor)
        self.assertEqual(self.client.get(reverse("pedigree:lookup_index")).status_code, 403)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("pedigree:lookup_index")).status_code, 200)

    def test_only_admin_deletes_dog(self):
        d = make_dog("D", "M")
        self.client.force_login(self.editor)
        self.assertEqual(self.client.post(reverse("pedigree:dog_delete", args=[d.pk])).status_code, 403)
        self.client.force_login(self.admin)
        self.client.post(reverse("pedigree:dog_delete", args=[d.pk]))
        self.assertFalse(Dog.objects.filter(pk=d.pk).exists())


class PagesRenderTests(BaseViewTest):
    def setUp(self):
        self.client.force_login(self.admin)
        self.sire = make_dog("Rocky", "M", status="external")
        self.dam = make_dog("Bella", "F")
        self.dog = make_dog("Luna", "F", sire=self.sire, dam=self.dam, variety=Variety.objects.first())
        DogMedia.objects.create(dog=self.dog, url="https://x.test/a.jpg", is_cover=True)
        DogMedia.objects.create(dog=self.dog, kind="video", url="https://x.test/v.mp4")
        HealthRecord.objects.create(dog=self.dog, test_type=HealthTestType.objects.first(), result="carrier")
        self.litter = Litter.objects.create(code="L-1", sire=self.sire, dam=self.dam)

    def test_all_main_pages_render(self):
        urls = [
            reverse("core:dashboard"), reverse("core:settings"),
            reverse("pedigree:dog_list"), reverse("pedigree:dog_create"),
            reverse("pedigree:dog_detail", args=[self.dog.pk]),
            reverse("pedigree:dog_update", args=[self.dog.pk]),
            reverse("pedigree:pedigree", args=[self.dog.pk]),
            reverse("pedigree:pedigree", args=[self.dog.pk]) + "?gen=5",
            reverse("pedigree:temperament_edit", args=[self.dog.pk]),
            reverse("pedigree:litter_list"), reverse("pedigree:litter_create"),
            reverse("pedigree:litter_detail", args=[self.litter.pk]),
            reverse("pedigree:lookup_index"),
            reverse("pedigree:lookup_list", args=["varieties"]),
            reverse("pedigree:lookup_create", args=["varieties"]),
        ]
        for res in ("health", "medical", "weight", "media", "registration", "title", "temperament-test"):
            urls.append(reverse("pedigree:child_add", args=[self.dog.pk, res]))
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_dog_list_filters(self):
        r = self.client.get(reverse("pedigree:dog_list"), {"q": "lun", "sex": "F"})
        self.assertEqual([d.name for d in r.context["dogs"]], ["Luna"])


class WorkflowTests(BaseViewTest):
    def setUp(self):
        self.client.force_login(self.editor)

    def test_create_dog_with_parents(self):
        sire, dam = make_dog("S", "M"), make_dog("D", "F")
        variety = Variety.objects.get(name__startswith="ردنوز")
        breed = variety.breed
        r = self.client.post(reverse("pedigree:dog_create"), {
            "name": "Pup", "sex": "M", "status": "in_kennel", "sire": sire.pk, "dam": dam.pk,
            "breed": breed.pk, "variety": variety.pk, "country_of_origin": "ایران",
        })
        self.assertEqual(r.status_code, 302, getattr(getattr(r, "context", None), "get", lambda k: None)("form"))
        pup = Dog.objects.get(name="Pup")
        self.assertEqual((pup.sire, pup.dam, pup.created_by), (sire, dam, self.editor))

    def test_form_rejects_female_sire_choice(self):
        female = make_dog("F", "F")
        r = self.client.post(reverse("pedigree:dog_create"), {
            "name": "Pup", "sex": "M", "status": "in_kennel", "sire": female.pk,
        })
        self.assertEqual(r.status_code, 200)  # فرم با خطا برگشت (female در queryset پدر نیست)
        self.assertFalse(Dog.objects.filter(name="Pup").exists())

    def test_add_health_record_and_media(self):
        dog = make_dog("D", "M")
        t = HealthTestType.objects.first()
        self.client.post(reverse("pedigree:child_add", args=[dog.pk, "health"]), {"test_type": t.pk, "result": "clear"})
        self.assertEqual(dog.health_records.count(), 1)
        self.client.post(reverse("pedigree:child_add", args=[dog.pk, "media"]),
                         {"kind": "photo", "url": "https://bucket.test/a.jpg", "sort_order": 0, "is_cover": "on"})
        m = dog.media.get()
        self.assertTrue(m.is_cover)
        r = self.client.post(reverse("pedigree:media_cover", args=[dog.pk, m.pk]))
        self.assertEqual(r.status_code, 302)

    def test_unknown_child_resource_404(self):
        dog = make_dog("D", "M")
        self.assertEqual(self.client.get(f"/panel/dogs/{dog.pk}/r/nope/add/").status_code, 404)

    def test_lookup_create_with_safe_next(self):
        self.client.force_login(self.admin)
        url = reverse("pedigree:lookup_create", args=["varieties"])
        breed = Breed.objects.first().pk
        r = self.client.post(url, {"breed": breed, "name": "ردنوز ویژه", "sort_order": 0, "is_active": "on", "next": "/panel/dogs/new/"})
        self.assertRedirects(r, "/panel/dogs/new/", fetch_redirect_response=False)
        r = self.client.post(url, {"breed": breed, "name": "دیگر", "sort_order": 0, "is_active": "on", "next": "https://evil.test/"})
        # next خارجی نادیده گرفته می‌شود؛ به فهرست زیررده‌های همان نژاد برمی‌گردد
        self.assertEqual(r["Location"], reverse("pedigree:lookup_list", args=["varieties"]) + f"?breed={breed}")

    def test_lookup_in_use_cannot_be_deleted(self):
        self.client.force_login(self.admin)
        v = Variety.objects.first()
        make_dog("D", "M", variety=v)
        r = self.client.post(reverse("pedigree:lookup_delete", args=["varieties", v.pk]))
        self.assertEqual(r.status_code, 302)
        self.assertTrue(Variety.objects.filter(pk=v.pk).exists())


class SeedTests(TestCase):
    def test_seed_is_idempotent(self):
        call_command("seed_pedigree", verbosity=0)
        n = Variety.objects.count()
        call_command("seed_pedigree", verbosity=0)
        self.assertEqual(Variety.objects.count(), n)
        self.assertTrue(Variety.objects.filter(name__contains="APBT").exists())
        self.assertTrue(Breed.objects.filter(name="پیت‌بول").exists())
        self.assertFalse(Variety.objects.filter(breed__isnull=True).exists())


class DeleteFlowTests(BaseViewTest):
    def test_child_record_delete(self):
        self.client.force_login(self.editor)
        dog = make_dog("D", "M")
        rec = HealthRecord.objects.create(dog=dog, test_type=HealthTestType.objects.first(), result="clear")
        url = reverse("pedigree:child_delete", args=[dog.pk, "health", rec.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.post(url).status_code, 302)
        self.assertFalse(HealthRecord.objects.filter(pk=rec.pk).exists())

    def test_unused_lookup_delete_and_cannot_touch_other_dogs_records(self):
        self.client.force_login(self.admin)
        v = Variety.objects.create(name="موقت", breed=Breed.objects.first())
        url = reverse("pedigree:lookup_delete", args=["varieties", v.pk])
        self.assertEqual(self.client.post(url).status_code, 302)
        self.assertFalse(Variety.objects.filter(pk=v.pk).exists())
        # رکورد سگ A از مسیر سگ B قابل حذف نیست
        a, b = make_dog("A", "M"), make_dog("B", "M")
        rec = HealthRecord.objects.create(dog=a, test_type=HealthTestType.objects.first(), result="clear")
        self.client.force_login(self.editor)
        r = self.client.post(reverse("pedigree:child_delete", args=[b.pk, "health", rec.pk]))
        self.assertEqual(r.status_code, 404)
