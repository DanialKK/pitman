from django import forms
from django.core.exceptions import ValidationError

from apps.core.forms import StyledForm, StyledModelForm
from apps.pedigree.forms import MultipleFileField

from . import sanitize, services
from .models import Category, Media, Post, PostSlugHistory, Tag
from .slugs import make_slug


class PostForm(StyledModelForm):
    """
    فرم نوشته. دکمه‌های فرم (action) وضعیت را تعیین می‌کنند:
      draft → پیش‌نویس ؛ publish → منتشرشده ؛ بدون action → همان مقدار فیلد وضعیت.
    """

    tags_text = forms.CharField(label="برچسب‌ها", required=False, widget=forms.TextInput(attrs={"placeholder": "مثلاً: تغذیه، توله، واکسن"}),
                                help_text="با ویرگول جدا کنید؛ برچسب جدید خودکار ساخته می‌شود.")
    cover = forms.ModelChoiceField(label="تصویر شاخص", required=False, queryset=Media.objects.filter(kind=Media.Kind.IMAGE),
                                   widget=forms.HiddenInput)
    categories = forms.ModelMultipleChoiceField(label="دسته‌بندی‌ها", required=False, queryset=Category.objects.none(),
                                                widget=forms.CheckboxSelectMultiple,
                                                help_text="اگر انتخاب نکنید، در «بدون دسته‌بندی» قرار می‌گیرد.")

    class Meta:
        model = Post
        fields = ["title", "slug", "excerpt", "content", "categories", "cover", "status", "published_at",
                  "is_featured", "meta_title", "meta_description"]
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "عنوان نوشته", "style": "font-size:1.35rem;font-weight:700;padding:.7rem 1rem"}),
            "slug": forms.TextInput(attrs={"dir": "ltr", "placeholder": "slug"}),
            "meta_title": forms.TextInput(attrs={"maxlength": 70}),
            "meta_description": forms.Textarea(attrs={"rows": 2, "maxlength": 200}),
            "excerpt": forms.Textarea(attrs={"rows": 3, "maxlength": 500}),
            "content": forms.Textarea(attrs={"rows": 18}),
            "published_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["categories"].queryset = Category.objects.all()
        self.fields["categories"].label_from_instance = lambda c: c.path_name
        self.fields["excerpt"].required = True
        self.fields["content"].required = False  # با clean_content بررسی می‌شود (ویرایشگر ممکن است متن خالی بدهد)
        self.fields["status"].choices = [(v, l) for v, l in Post.Status.choices if v != Post.Status.TRASHED]
        self.fields["published_at"].input_formats = ["%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"]
        self.fields["published_at"].required = False
        self.fields["slug"].required = False
        if self.instance.pk:
            self.initial.setdefault("tags_text", services.tags_as_text(self.instance))
            if self.instance.published_at:
                from django.utils import timezone

                self.initial["published_at"] = timezone.localtime(self.instance.published_at).strftime("%Y-%m-%dT%H:%M")

    def clean_slug(self):
        raw = (self.cleaned_data.get("slug") or "").strip()
        if not raw:
            return ""
        slug = make_slug(raw, 200)
        if not slug:
            raise ValidationError("اسلاگ باید حداقل یک حرف یا عدد داشته باشد.")
        pk = self.instance.pk or 0
        if Post.objects.filter(slug=slug).exclude(pk=pk).exists() or PostSlugHistory.objects.filter(slug=slug).exclude(post_id=pk).exists():
            raise ValidationError("این اسلاگ قبلاً برای نوشتهٔ دیگری استفاده شده است.")
        return slug

    def clean_content(self):
        html = sanitize.sanitize_html(self.cleaned_data.get("content") or "")
        if not sanitize.html_to_text(html) and not sanitize.extract_media_ids(html) and "<img" not in html and "<video" not in html and "<iframe" not in html:
            raise ValidationError("متن کامل نمی‌تواند خالی باشد.")
        return html

    def clean(self):
        data = super().clean()
        action = self.data.get("action")
        if action == "draft":
            data["status"] = Post.Status.DRAFT
        elif action == "publish":
            data["status"] = Post.Status.PUBLISHED
        if data.get("status") == Post.Status.PUBLISHED and not data.get("published_at") and self.instance.published_at:
            data["published_at"] = self.instance.published_at
        return data

    def save(self, commit=True):
        post = super().save(commit=False)
        if not commit:
            return post
        post.save()
        self.save_m2m()
        if not post.categories.exists():
            post.categories.add(Category.get_default())
        services.apply_tags(post, self.cleaned_data.get("tags_text", ""))
        return post


class CategoryForm(StyledModelForm):
    class Meta:
        model = Category
        fields = ["name", "slug", "parent", "description", "sort_order", "meta_title", "meta_description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["slug"].required = False
        qs = Category.objects.all()
        if self.instance.pk:
            qs = qs.exclude(pk__in={self.instance.pk} | self.instance.descendant_ids())
        self.fields["parent"].queryset = qs
        self.fields["parent"].label_from_instance = lambda c: c.path_name

    def clean_slug(self):
        raw = (self.cleaned_data.get("slug") or "").strip()
        if not raw:
            return ""
        slug = make_slug(raw)
        if not slug:
            raise ValidationError("اسلاگ باید حداقل یک حرف یا عدد داشته باشد.")
        if Category.objects.filter(slug=slug).exclude(pk=self.instance.pk or 0).exists():
            raise ValidationError("این اسلاگ قبلاً استفاده شده است.")
        return slug


class TagForm(StyledModelForm):
    class Meta:
        model = Tag
        fields = ["name", "slug", "description"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["slug"].required = False

    def clean_slug(self):
        raw = (self.cleaned_data.get("slug") or "").strip()
        if not raw:
            return ""
        slug = make_slug(raw, 100)
        if not slug:
            raise ValidationError("اسلاگ باید حداقل یک حرف یا عدد داشته باشد.")
        if Tag.objects.filter(slug=slug).exclude(pk=self.instance.pk or 0).exists():
            raise ValidationError("این اسلاگ قبلاً استفاده شده است.")
        return slug


class MediaEditForm(StyledModelForm):
    class Meta:
        model = Media
        fields = ["title", "alt_text", "caption"]


class MediaUploadForm(StyledForm):
    files = MultipleFileField(label="فایل‌ها (عکس و فیلم)", required=False)
    links = forms.CharField(label="یا لینک مستقیم (هر خط یکی)", required=False,
                            widget=forms.Textarea(attrs={"rows": 3, "dir": "ltr", "placeholder": "https://.../photo.jpg"}))

    def clean(self):
        data = super().clean()
        links = [ln.strip() for ln in (data.get("links") or "").splitlines() if ln.strip()]
        field = forms.URLField()
        bad = []
        for ln in links:
            try:
                field.clean(ln)
            except ValidationError:
                bad.append(ln)
        if bad:
            raise ValidationError([f"لینک نامعتبر: {b}" for b in bad])
        if not data.get("files") and not links:
            raise ValidationError("حداقل یک فایل یا لینک وارد کنید.")
        data["link_list"] = links
        return data


class PostFilterForm(StyledForm):
    q = forms.CharField(label="جستجو", required=False, widget=forms.TextInput(attrs={"placeholder": "عنوان، متن یا اسلاگ"}))
    category = forms.ModelChoiceField(label="دسته", required=False, queryset=Category.objects.none(), empty_label="همه")
    tag = forms.ModelChoiceField(label="برچسب", required=False, queryset=Tag.objects.none(), empty_label="همه")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.all()
        self.fields["category"].label_from_instance = lambda c: c.path_name
        self.fields["tag"].queryset = Tag.objects.all()
