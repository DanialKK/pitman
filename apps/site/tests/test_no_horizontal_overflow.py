from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.blog.models import Category, Post
from apps.pedigree.tests.factories import make_dog


class NoHorizontalOverflowTests(TestCase):
    """
    The pages are RTL, so anything pushed off the LEFT edge (for example `left:-10000px` on a hidden
    honeypot field) makes the whole page scroll sideways. Hidden fields must stay in the normal flow.
    """

    @classmethod
    def setUpTestData(cls):
        cls.dog = make_dog("OverflowDog", "M", is_public=True)
        cls.post = Post.objects.create(
            title="نوشتهٔ تست", content="<p>متن</p>", status="published",
            published_at=timezone.now() - timedelta(days=1),
        )
        cls.post.categories.set([Category.objects.create(name="دستهٔ تست")])

    def pages(self):
        return {
            "dog": reverse("site:dog_detail", args=[self.dog.slug]),
            "post": reverse("site:post_detail", args=[self.post.slug]),
            "contact": reverse("site:contact"),
            "blog": reverse("site:blog_list"),
        }

    def test_no_element_is_moved_off_screen(self):
        for name, url in self.pages().items():
            html = self.client.get(url).content.decode()
            with self.subTest(page=name):
                self.assertNotIn("10000px", html)
                self.assertNotIn("left:-", html.replace(" ", ""))

    def test_honeypot_fields_still_render(self):
        for name in ("dog", "post", "contact"):
            html = self.client.get(self.pages()[name]).content.decode()
            with self.subTest(page=name):
                self.assertIn('name="website"', html)

    def test_page_body_clips_stray_horizontal_overflow(self):
        self.assertContains(self.client.get(self.pages()["blog"]), "overflow-x-clip")
