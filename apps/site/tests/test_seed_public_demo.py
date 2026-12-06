import tempfile

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.blog.models import Post
from apps.pedigree.models import Breed, Dog, DogMedia, Variety


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class SeedPublicDemoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_public_demo", verbosity=0)

    def test_is_idempotent(self):
        dogs, posts = Dog.objects.count(), Post.objects.count()
        call_command("seed_public_demo", verbosity=0)
        self.assertEqual(Dog.objects.count(), dogs)
        self.assertEqual(Post.objects.count(), posts)

    def test_public_pages_render(self):
        urls = [reverse("site:home"), reverse("site:rules"), reverse("site:contact")]
        for breed in Breed.objects.all():
            urls.append(reverse("site:breed_detail", args=[breed.slug]))
        for variety in Variety.objects.all():
            urls.append(reverse("site:variety_detail", args=[variety.breed.slug, variety.slug]))
        for dog in Dog.objects.filter(is_public=True):
            urls.append(reverse("site:dog_detail", args=[dog.slug]))
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_hidden_items_stay_hidden(self):
        ghost = Dog.objects.get(name="Ghost")
        self.assertEqual(self.client.get(reverse("site:dog_detail", args=[ghost.slug])).status_code, 404)
        self.assertEqual(Post.objects.live().filter(title__contains="نباید دیده شود").count(), 0)

    def test_public_dogs_have_photos(self):
        self.assertTrue(DogMedia.objects.exists())
        for dog in Dog.objects.filter(is_public=True):
            self.assertTrue(dog.media.exists(), dog.name)
