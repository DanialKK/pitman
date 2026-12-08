from django.template import Context, Template
from django.test import SimpleTestCase

from apps.core.templatetags.core_tags import ICONS


class IconTagTests(SimpleTestCase):
    def test_new_and_reused_icons_render(self):
        for name in ("phone", "shield-check", "newspaper", "arrow-left", "document-text", "paw", "mail"):
            self.assertIn(name, ICONS)
            html = Template('{% load core_tags %}{% icon name "h-4 w-4" %}').render(Context({"name": name}))
            self.assertIn('<svg class="h-4 w-4" viewBox="0 0 24 24"', html, name)
            self.assertIn(ICONS[name], html, name)
