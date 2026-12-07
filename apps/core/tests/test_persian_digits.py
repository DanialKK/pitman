from types import SimpleNamespace

from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase, TestCase
from django.urls import reverse

from apps.core.middleware import PersianDigitsMiddleware, persianize_html
from apps.pedigree.models import Breed, Variety
from apps.pedigree.tests.factories import make_dog


def run(html, *, namespace="site", status=200, content_type="text/html; charset=utf-8", streaming=False):
    request = RequestFactory().get("/")
    request.resolver_match = SimpleNamespace(namespace=namespace)

    def get_response(_):
        if streaming:
            from django.http import StreamingHttpResponse
            return StreamingHttpResponse([html.encode()], content_type=content_type)
        r = HttpResponse(html, status=status, content_type=content_type)
        r["Content-Length"] = str(len(r.content))
        return r

    return PersianDigitsMiddleware(get_response)(request)


class PersianizeHtmlTests(SimpleTestCase):
    def test_text_nodes(self):
        self.assertEqual(persianize_html("<p>سال 1405 و 20 سگ</p>"), "<p>سال ۱۴۰۵ و ۲۰ سگ</p>")

    def test_attributes_and_urls_untouched(self):
        html = '<a href="/our-dogs/dog/dog-12/" title="a1" class="w-1/2">3</a><input value="12" data-count="5">'
        self.assertEqual(
            persianize_html(html),
            '<a href="/our-dogs/dog/dog-12/" title="a1" class="w-1/2">۳</a><input value="12" data-count="5">',
        )

    def test_attribute_with_gt_sign(self):
        self.assertEqual(persianize_html('<a x-on:click="a > 1">1</a>'), '<a x-on:click="a > 1">۱</a>')

    def test_entities_untouched(self):
        self.assertEqual(persianize_html("<p>&#123; &#x1F; &amp; 4</p>"), "<p>&#123; &#x1F; &amp; ۴</p>")

    def test_script_style_jsonld_untouched(self):
        html = (
            '<script type="application/ld+json">{"a": 12}</script><script>var x = 5;</script>'
            "<style>.w-1\\/2{width:50%}</style><p>7</p>"
        )
        out = persianize_html(html)
        self.assertIn('{"a": 12}', out)
        self.assertIn("var x = 5;", out)
        self.assertIn("width:50%", out)
        self.assertTrue(out.endswith("<p>۷</p>"))

    def test_textarea_pre_code_untouched(self):
        html = "<textarea>12</textarea><pre>34</pre><code>56</code><b>78</b>"
        self.assertEqual(persianize_html(html), "<textarea>12</textarea><pre>34</pre><code>56</code><b>۷۸</b>")

    def test_keep_latin_zone(self):
        html = '<p>کد 1: <span data-keep-latin dir="ltr">AB12-<b>3</b>X</span> و 2</p>'
        self.assertEqual(persianize_html(html), '<p>کد ۱: <span data-keep-latin dir="ltr">AB12-<b>3</b>X</span> و ۲</p>')

    def test_keep_latin_nested_same_tag(self):
        html = '<span data-keep-latin><span>1</span>2</span>3'
        self.assertEqual(persianize_html(html), '<span data-keep-latin><span>1</span>2</span>۳')

    def test_blog_html(self):
        html = '<h2>بخش 2</h2><p>وزن 30 کیلو</p><img src="/m/photo-1.jpg" alt="عکس 1"><ul><li>3</li></ul>'
        out = persianize_html(html)
        self.assertIn("<h2>بخش ۲</h2>", out)
        self.assertIn("<p>وزن ۳۰ کیلو</p>", out)
        self.assertIn('src="/m/photo-1.jpg" alt="عکس 1"', out)
        self.assertIn("<li>۳</li>", out)

    def test_fragment_without_html_wrapper(self):
        self.assertEqual(persianize_html("۱ <li>2</li>"), "۱ <li>۲</li>")


class MiddlewareTests(SimpleTestCase):
    def test_site_page_converted_and_length_fixed(self):
        r = run("<p>12</p>")
        self.assertEqual(r.content.decode(), "<p>۱۲</p>")
        self.assertEqual(r["Content-Length"], str(len(r.content)))

    def test_404_converted(self):
        self.assertEqual(run("<p>404</p>", status=404).content.decode(), "<p>۴۰۴</p>")

    def test_other_status_untouched(self):
        self.assertEqual(run("<p>12</p>", status=302).content.decode(), "<p>12</p>")

    def test_non_site_namespace_untouched(self):
        self.assertEqual(run("<p>12</p>", namespace="pedigree").content.decode(), "<p>12</p>")

    def test_no_resolver_match_untouched(self):
        request = RequestFactory().get("/nope/")
        r = PersianDigitsMiddleware(lambda _: HttpResponse("<p>12</p>"))(request)
        self.assertEqual(r.content.decode(), "<p>12</p>")

    def test_non_html_untouched(self):
        self.assertEqual(run("[1]", content_type="application/json").content.decode(), "[1]")

    def test_streaming_untouched(self):
        r = run("<p>12</p>", streaming=True)
        self.assertEqual(b"".join(r.streaming_content), b"<p>12</p>")


class PublicDogCodeTests(TestCase):
    def test_code_stays_latin_and_other_digits_are_persian(self):
        breed = Breed.objects.create(name="نژاد")
        variety = Variety.objects.create(breed=breed, name="زیر")
        dog = make_dog("Rex", "M", is_public=True, breed=breed, variety=variety)
        r = self.client.get(reverse("site:dog_detail", args=[dog.slug]))
        self.assertContains(r, f'<span data-keep-latin dir="ltr" class="font-bold tracking-widest text-steel-800">{dog.display_code}</span>')
        self.assertContains(r, reverse("site:dog_detail", args=[dog.slug]))

    def test_panel_pages_untouched(self):
        r = self.client.get(reverse("accounts:login"))
        self.assertEqual(r.status_code, 200)
