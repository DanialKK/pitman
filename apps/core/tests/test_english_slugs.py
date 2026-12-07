import importlib

from django.apps import apps as django_apps
from django.core.exceptions import ValidationError
from django.forms import modelform_factory
from django.test import SimpleTestCase, TestCase

from apps.blog.forms import CategoryForm, PostForm, TagForm
from apps.blog.models import Category, Post, PostSlugHistory, Tag
from apps.core.forms import StyledModelForm
from apps.core.slugs import SLUG_INVALID, SLUG_UNIQUE, normalize_slug, validate_english_slug
from apps.pedigree.forms import DogForm
from apps.pedigree.models import Breed, Dog, Variety
from apps.pedigree.tests.factories import make_dog


def lookup_form(model, data):
    return modelform_factory(model, form=StyledModelForm, fields=getattr(model, "FORM_FIELDS", "__all__"))(data)


def post_data(**kw):
    data = {"title": "تیتر", "excerpt": "کوتاه", "content": "<p>متن</p>", "status": "draft", "tags_text": ""}
    data.update(kw)
    return data


class ValidatorTests(SimpleTestCase):
    def test_valid(self):
        for ok in ("pit-bull", "a1", "dog-ab12cd34", "x"):
            validate_english_slug(ok)

    def test_invalid(self):
        for bad in ("", "Pit", "pit_bull", "pit bull", "-a", "a-", "a--b", "نژاد", "pit-بول"):
            with self.assertRaises(ValidationError, msg=bad):
                validate_english_slug(bad)

    def test_normalize(self):
        self.assertEqual(normalize_slug("  Pit  Bull "), "pit-bull")
        self.assertEqual(normalize_slug("a--b-"), "a-b")


class LookupFormTests(TestCase):
    def test_breed_slug_is_normalized_and_saved(self):
        form = lookup_form(Breed, {"name": "پیت‌بول", "slug": " Pit Bull ", "sort_order": 0, "is_active": "on"})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().slug, "pit-bull")

    def test_non_english_underscore_and_reserved_are_rejected(self):
        for bad in ("پیت-بول", "pit_bull", "dog"):
            form = lookup_form(Breed, {"name": "الف", "slug": bad, "sort_order": 0, "is_active": "on"})
            self.assertFalse(form.is_valid(), bad)
            self.assertIn("slug", form.errors, bad)
        form = lookup_form(Breed, {"name": "الف", "slug": "پیت", "sort_order": 0, "is_active": "on"})
        form.is_valid()
        self.assertIn(SLUG_INVALID, form.errors["slug"])

    def test_help_text_and_field_present(self):
        form = lookup_form(Breed, {})
        self.assertEqual(form.fields["slug"].help_text, "فقط حروف انگلیسی کوچک، عدد و خط تیره")
        self.assertIn("slug", Variety.FORM_FIELDS)

    def test_breed_duplicate_gets_friendly_message(self):
        Breed.objects.create(name="الف", slug="pit-bull")
        form = lookup_form(Breed, {"name": "ب", "slug": "pit-bull", "sort_order": 0, "is_active": "on"})
        self.assertFalse(form.is_valid())
        self.assertEqual(form.errors["slug"], [SLUG_UNIQUE])

    def test_variety_duplicate_only_within_same_breed(self):
        a, b = Breed.objects.create(name="الف"), Breed.objects.create(name="ب")
        Variety.objects.create(breed=a, name="ز۱", slug="euro")
        data = {"name": "ز۲", "slug": "euro", "sort_order": 0, "is_active": "on"}
        same = lookup_form(Variety, {**data, "breed": a.pk})
        self.assertFalse(same.is_valid())
        self.assertIn(SLUG_UNIQUE, " ".join(same.non_field_errors()) + " ".join(same.errors.get("slug", [])))
        self.assertTrue(lookup_form(Variety, {**data, "breed": b.pk}).is_valid())


class FallbackSlugTests(TestCase):
    def test_breed_and_variety(self):
        b1 = Breed.objects.create(name="الف", name_en="Pit Bull")
        b2 = Breed.objects.create(name="ب")
        b3 = Breed.objects.create(name="ج", name_en="Dog")  # رزرو
        self.assertEqual(b1.slug, "pit-bull")
        self.assertEqual(b2.slug, f"breed-{b2.pk}")
        self.assertEqual(b3.slug, f"breed-{b3.pk}")
        v1 = Variety.objects.create(breed=b1, name="الف", name_en="APBT")
        v2 = Variety.objects.create(breed=b1, name="ب")
        self.assertEqual((v1.slug, v2.slug), ("apbt", f"variety-{v2.pk}"))

    def test_typed_slug_kept_and_stable_on_rename(self):
        b = Breed.objects.create(name="الف", slug="my-breed")
        b.name, b.name_en = "نام تازه", "New Name"
        b.save()
        b.refresh_from_db()
        self.assertEqual(b.slug, "my-breed")

    def test_dog(self):
        d = make_dog("Rex", "M")
        self.assertEqual(d.slug, f"dog-{d.code.lower()}")
        typed = make_dog("Max", "M", slug="max-the-dog")
        self.assertEqual(typed.slug, "max-the-dog")
        d.name = "Other"
        d.save()
        d.refresh_from_db()
        self.assertEqual(d.slug, f"dog-{d.code.lower()}")

    def test_dog_form_has_normalizing_slug_field(self):
        self.assertIn("slug", DogForm().fields)
        form_class = modelform_factory(Dog, fields=["name", "slug"])
        ok = form_class({"name": "Rex", "slug": "Rex Two"})
        ok.is_valid()
        self.assertEqual(ok.cleaned_data["slug"], "rex-two")
        bad = form_class({"name": "Rex", "slug": "رکس"})
        self.assertFalse(bad.is_valid())
        self.assertIn(SLUG_INVALID, bad.errors["slug"])

    def test_blog_models(self):
        p = Post.objects.create(title="سلام")
        c = Category.objects.create(name="دستهٔ من")
        t = Tag.objects.create(name="برچسب")
        self.assertEqual(p.slug, f"post-{p.pk}")
        self.assertEqual(c.slug, f"category-{c.pk}")
        self.assertEqual(t.slug, f"tag-{t.pk}")
        p.title = "عنوان تازه"
        p.save()
        p.refresh_from_db()
        self.assertEqual(p.slug, f"post-{p.pk}")


class BlogFormTests(TestCase):
    def test_post_persian_slug_rejected_and_english_normalized(self):
        bad = PostForm(post_data(slug="سلام"))
        self.assertFalse(bad.is_valid())
        self.assertIn(SLUG_INVALID, bad.errors["slug"])
        good = PostForm(post_data(slug="My First Post"))
        self.assertTrue(good.is_valid(), good.errors)
        self.assertEqual(good.cleaned_data["slug"], "my-first-post")

    def test_post_slug_required_to_publish_but_not_for_drafts(self):
        self.assertTrue(PostForm(post_data(slug="")).is_valid())
        form = PostForm(post_data(slug="", status="published"))
        self.assertFalse(form.is_valid())
        self.assertIn("slug", form.errors)
        self.assertTrue(PostForm(post_data(slug="ok-slug", status="published")).is_valid())

    def test_post_uniqueness_messages(self):
        a = Post.objects.create(title="الف", slug="taken")
        form = PostForm(post_data(slug="taken"))
        self.assertFalse(form.is_valid())
        self.assertIn(SLUG_UNIQUE, form.errors["slug"])
        a.slug = "renamed"
        a.save()  # "taken" is now an old slug of a
        self.assertTrue(PostSlugHistory.objects.filter(slug="taken").exists())
        form = PostForm(post_data(slug="taken"))
        self.assertFalse(form.is_valid())
        self.assertIn(SLUG_UNIQUE, form.errors["slug"])

    def test_category_and_tag_forms(self):
        Category.objects.create(name="الف", slug="cat-a")
        form = CategoryForm({"name": "ب", "slug": "cat-a", "sort_order": 0})
        self.assertFalse(form.is_valid())
        self.assertIn(SLUG_UNIQUE, form.errors["slug"])
        self.assertFalse(CategoryForm({"name": "ب", "slug": "دسته", "sort_order": 0}).is_valid())
        tag = TagForm({"name": "ت", "slug": "Tag One"})
        self.assertTrue(tag.is_valid(), tag.errors)
        self.assertEqual(tag.cleaned_data["slug"], "tag-one")
        self.assertFalse(TagForm({"name": "ث", "slug": "برچسب"}).is_valid())


class RegenerateMigrationTests(TestCase):
    def test_non_ascii_slugs_are_regenerated_without_history(self):
        mod = importlib.import_module("apps.pedigree.migrations.0018_data_english_slugs")
        breed = Breed.objects.create(name="الف", name_en="German Shepherd")
        plain = Breed.objects.create(name="ب")
        variety = Variety.objects.create(breed=breed, name="ز")
        dog = make_dog("Rex", "M")
        post = Post.objects.create(title="پست")
        cat = Category.objects.create(name="دسته")
        tag = Tag.objects.create(name="برچسب")
        keep = Post.objects.create(title="ok", slug="keep-me")
        PostSlugHistory.objects.create(post=post, slug="اسلاگ-قدیمی")
        PostSlugHistory.objects.create(post=post, slug="old-english")
        Breed.objects.filter(pk=breed.pk).update(slug="آلمانی")
        Breed.objects.filter(pk=plain.pk).update(slug="Plain_Breed")
        Variety.objects.filter(pk=variety.pk).update(slug="اروپایی")
        Dog.objects.filter(pk=dog.pk).update(slug="رکس-ab12")
        Post.objects.filter(pk=post.pk).update(slug="پست-من")
        Category.objects.filter(pk=cat.pk).update(slug="دستهٔ-من")
        Tag.objects.filter(pk=tag.pk).update(slug="برچسب")

        mod.regenerate(django_apps, None)

        def slug(obj):
            return type(obj).objects.get(pk=obj.pk).slug

        self.assertEqual(slug(breed), "german-shepherd")
        self.assertEqual(slug(plain), f"breed-{plain.pk}")
        self.assertEqual(slug(variety), f"variety-{variety.pk}")
        self.assertEqual(slug(dog), f"dog-{dog.code.lower()}")
        self.assertEqual(slug(post), f"post-{post.pk}")
        self.assertEqual(slug(cat), f"category-{cat.pk}")
        self.assertEqual(slug(tag), f"tag-{tag.pk}")
        self.assertEqual(slug(keep), "keep-me")
        self.assertEqual(list(PostSlugHistory.objects.values_list("slug", flat=True)), ["old-english"])
