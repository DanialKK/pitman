from django.test import TestCase

from apps.blog import sanitize
from apps.blog.models import Media
from apps.blog.render import render_html
from apps.blog.video import is_allowed_embed, resolve_video


class SanitizeTests(TestCase):
    def clean(self, html):
        return sanitize.sanitize_html(html)

    def test_scripts_handlers_and_styles_removed(self):
        out = self.clean('<p onclick="x()" style="color:red">سلام<script>alert(1)</script></p><img src="a.jpg" onerror="alert(1)">')
        self.assertEqual(out, '<p>سلام</p><img src="a.jpg">')

    def test_dangerous_urls_removed(self):
        out = self.clean('<a href="javascript:alert(1)">x</a><a href="https://ok.test">y</a><img src="javascript:alert(1)"><img src="data:image/png;base64,AAAA">')
        self.assertNotIn("javascript", out)
        self.assertNotIn("data:", out)
        self.assertIn('href="https://ok.test"', out)

    def test_links_get_rel_and_only_blank_target(self):
        out = self.clean('<a href="https://x.test" target="_blank">a</a><a href="https://y.test" target="_self">b</a>')
        self.assertIn('target="_blank"', out)
        self.assertNotIn("_self", out)
        self.assertEqual(out.count('rel="noopener noreferrer"'), 2)

    def test_h1_becomes_h2(self):
        self.assertEqual(self.clean("<h1>عنوان</h1>"), "<h2>عنوان</h2>")

    def test_class_whitelist(self):
        out = self.clean('<p class="align-center evil blog-note">x</p><table class="blog-table hack"><tr><td>1</td></tr></table>')
        self.assertIn('class="align-center blog-note"', out)
        self.assertIn('class="blog-table"', out)
        self.assertNotIn("evil", out)
        self.assertNotIn("hack", out)
        self.assertEqual(self.clean('<p class="evil">x</p>'), "<p>x</p>")

    def test_iframe_only_for_allowed_hosts(self):
        good = '<iframe src="https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ" allowfullscreen></iframe>'
        self.assertIn("youtube-nocookie.com/embed/dQw4w9WgXcQ", self.clean(good))
        for bad in ('<iframe src="https://evil.test/x"></iframe>', '<iframe src="javascript:alert(1)"></iframe>',
                    '<iframe srcdoc="<script>1</script>"></iframe>', '<iframe src="https://www.youtube.com.evil.test/embed/x"></iframe>',
                    '<iframe src="https://www.youtube.com/embed/x" onload="x()"></iframe>'):
            out = self.clean(bad)
            self.assertNotIn("evil", out, bad)
            self.assertNotIn("srcdoc", out, bad)
            self.assertNotIn("onload", out, bad)
            if "evil" in bad or "javascript" in bad or "srcdoc" in bad:
                self.assertNotIn("<iframe", out, bad)

    def test_media_id_must_be_digits(self):
        self.assertIn('data-media-id="12"', self.clean('<img src="a.jpg" data-media-id="12">'))
        self.assertNotIn("data-media-id", self.clean('<img src="a.jpg" data-media-id="1 onerror=x">'))
        self.assertNotIn("data-media-id", self.clean('<img src="a.jpg" data-media-id="abc">'))

    def test_table_figure_video_structure_survives(self):
        html = ('<figure class="image align-center"><img src="a.jpg" alt="x" width="300" loading="lazy" data-media-id="3">'
                '<figcaption>زیرنویس</figcaption></figure>'
                '<figure class="blog-video"><div class="blog-video__frame"><video controls preload="metadata" data-media-id="4" src="v.mp4"></video></div>'
                '<figcaption>توضیح فیلم</figcaption></figure>'
                '<table class="blog-table"><thead><tr><th scope="col">الف</th><th colspan="2">ب</th></tr></thead><tbody><tr><td>۱</td><td rowspan="2">۲</td><td>۳</td></tr></tbody></table>')
        out = self.clean(html)
        for piece in ("<figcaption>زیرنویس</figcaption>", "<figcaption>توضیح فیلم</figcaption>", 'data-media-id="4"',
                      '<th scope="col">', 'colspan="2"', 'rowspan="2"', 'class="blog-video__frame"', "<video"):
            self.assertIn(piece, out)
        self.assertEqual(self.clean(out), out)  # idempotent

    def test_dir_attribute_and_lists(self):
        out = self.clean('<p dir="ltr">English</p><p dir="evil">x</p><ol start="3" type="a"><li>x</li></ol>')
        self.assertIn('<p dir="ltr">', out)
        self.assertNotIn("evil", out)
        self.assertIn('start="3"', out)

    def test_html_to_text_words_and_media_ids(self):
        html = "<p>سلام  دنیا</p><ul><li>الف</li><li>ب</li></ul><p>a &amp; b</p>"
        text = sanitize.html_to_text(html)
        self.assertEqual(text, "سلام دنیا الف ب a & b")
        self.assertEqual(sanitize.count_words(text), 6)
        self.assertEqual(sanitize.extract_media_ids('<img data-media-id="5"><video data-media-id="9">'), {5, 9})
        self.assertEqual(sanitize.sanitize_html(""), "")
        self.assertEqual(sanitize.html_to_text(None), "")


class VideoTests(TestCase):
    def test_resolve(self):
        self.assertEqual(resolve_video("https://youtu.be/dQw4w9WgXcQ")["src"], "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ")
        self.assertEqual(resolve_video("https://vimeo.com/123456")["kind"], "iframe")
        self.assertEqual(resolve_video("https://www.aparat.com/v/AbC123")["kind"], "iframe")
        self.assertEqual(resolve_video("https://cdn.test/a.MP4")["kind"], "video")
        self.assertEqual(resolve_video("https://example.test/p")["kind"], "link")
        for bad in ("", "javascript:alert(1)", "ftp://x/y.mp4"):
            self.assertEqual(resolve_video(bad)["kind"], "none", bad)

    def test_allowed_embed(self):
        self.assertTrue(is_allowed_embed("https://player.vimeo.com/video/123"))
        self.assertFalse(is_allowed_embed("https://player.vimeo.com.evil.test/video/1"))
        self.assertFalse(is_allowed_embed("https://www.youtube.com/embed/x\"onload=\"y"))


class RenderTests(TestCase):
    def setUp(self):
        self.media = Media.objects.create(kind="image", external_url="https://cdn.test/a.jpg", alt_text="الف")

    def test_media_src_resolved_from_id(self):
        html = f'<p>x</p><img src="/old/stale.jpg" alt="a" data-media-id="{self.media.pk}"><img src="/keep.jpg" alt="b">'
        out = render_html(html)
        self.assertIn('src="https://cdn.test/a.jpg"', out)
        self.assertNotIn("stale", out)
        self.assertIn('src="/keep.jpg"', out)

    def test_src_added_when_missing_and_missing_media_untouched(self):
        out = render_html(f'<video controls data-media-id="{self.media.pk}"></video><img src="/x.jpg" data-media-id="99999">')
        self.assertIn('src="https://cdn.test/a.jpg"', out)
        self.assertIn('src="/x.jpg"', out)

    def test_tables_wrapped(self):
        out = render_html('<table class="blog-table"><tr><td>1</td></tr></table>')
        self.assertTrue(out.startswith('<div class="blog-table-wrap"><table'))
        self.assertTrue(out.endswith("</table></div>"))
        self.assertEqual(render_html(""), "")

    def test_url_is_escaped(self):
        m = Media.objects.create(kind="image", external_url='https://cdn.test/a.jpg?x="1"&y=2')
        out = render_html(f'<img data-media-id="{m.pk}">')
        self.assertNotIn('"1"', out)
        self.assertIn("&amp;y=2", out)
