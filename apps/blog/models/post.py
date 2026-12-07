from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxLengthValidator
from django.db import models, transaction
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from apps.core.models import TimeStampedModel

from .. import sanitize
from apps.core.slugs import EnglishSlugField, assign_slug, finish_id_slug, unique_slug
from .taxonomy import Category

MAX_REVISIONS = 25
WORDS_PER_MINUTE = 180


class PostQuerySet(models.QuerySet):
    def not_trashed(self):
        return self.exclude(status=Post.Status.TRASHED)

    def live(self):
        """منتشرشده‌ی قابل‌نمایش در سایت (زمان انتشار رسیده)."""
        return self.filter(status=Post.Status.PUBLISHED, published_at__lte=timezone.now())

    def scheduled(self):
        return self.filter(status=Post.Status.PUBLISHED, published_at__gt=timezone.now())

    def drafts(self):
        return self.filter(status=Post.Status.DRAFT)

    def trashed(self):
        return self.filter(status=Post.Status.TRASHED)

    def in_category(self, category, include_children=True):
        ids = {category.pk} | (category.descendant_ids() if include_children else set())
        return self.filter(categories__in=ids).distinct()

    def search(self, q: str):
        q = (q or "").strip()
        if not q:
            return self
        return self.filter(Q(title__icontains=q) | Q(excerpt__icontains=q) | Q(content_plain__icontains=q)
                           | Q(slug__icontains=q)).distinct()


class Post(TimeStampedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "پیش‌نویس"
        PUBLISHED = "published", "منتشرشده"
        TRASHED = "trashed", "زباله‌دان"

    title = models.CharField("عنوان", max_length=200)
    slug = EnglishSlugField("اسلاگ", max_length=200, unique=True)
    excerpt = models.TextField("متن کوتاه", blank=True, validators=[MaxLengthValidator(500)],
                               help_text="چکیدهٔ نوشته (حداکثر ۵۰۰ نویسه) برای فهرست‌ها و اشتراک‌گذاری.")
    content = models.TextField("متن کامل", blank=True)
    content_plain = models.TextField(editable=False, blank=True)
    word_count = models.PositiveIntegerField("تعداد کلمه", default=0, editable=False)

    cover = models.ForeignKey("blog.Media", verbose_name="تصویر شاخص", null=True, blank=True,
                              on_delete=models.PROTECT, related_name="cover_of")
    categories = models.ManyToManyField("blog.Category", verbose_name="دسته‌بندی‌ها", related_name="posts")
    tags = models.ManyToManyField("blog.Tag", verbose_name="برچسب‌ها", blank=True, related_name="posts")
    media = models.ManyToManyField("blog.Media", verbose_name="رسانه‌های داخل متن", blank=True,
                                   editable=False, related_name="posts")

    status = models.CharField("وضعیت", max_length=10, choices=Status.choices, default=Status.DRAFT)
    published_at = models.DateTimeField("زمان انتشار", null=True, blank=True,
                                        help_text="اگر در آینده باشد، نوشته در آن زمان منتشر می‌شود (زمان‌بندی).")
    trashed_at = models.DateTimeField(null=True, blank=True, editable=False)
    is_featured = models.BooleanField("ویژه (سنجاق‌شده)", default=False)

    meta_title = models.CharField("عنوان سئو", max_length=70, blank=True)
    meta_description = models.CharField("توضیح سئو", max_length=200, blank=True)

    author = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="نویسنده", null=True, blank=True,
                               on_delete=models.SET_NULL, related_name="blog_posts", editable=False)
    last_edited_by = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="آخرین ویرایشگر", null=True, blank=True,
                                       on_delete=models.SET_NULL, related_name="+", editable=False)

    objects = PostQuerySet.as_manager()

    class Meta:
        verbose_name = "نوشته"
        verbose_name_plural = "نوشته‌ها"
        ordering = ["-published_at", "-created_at", "-id"]
        indexes = [
            models.Index(fields=["status", "-published_at"]),
            models.Index(fields=["is_featured"]),
        ]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("blog:post_detail", args=[self.pk])

    # ---------------------------------------------------------------- نمایش
    @property
    def is_live(self) -> bool:
        return self.status == self.Status.PUBLISHED and self.published_at is not None and self.published_at <= timezone.now()

    @property
    def is_scheduled(self) -> bool:
        return self.status == self.Status.PUBLISHED and self.published_at is not None and self.published_at > timezone.now()

    @property
    def status_label(self) -> str:
        return "زمان‌بندی‌شده" if self.is_scheduled else self.get_status_display()

    @property
    def reading_time(self) -> int:
        return max(1, round(self.word_count / WORDS_PER_MINUTE))

    @property
    def summary(self) -> str:
        """متن کوتاه؛ اگر خالی بود ابتدای متن کامل."""
        if self.excerpt.strip():
            return self.excerpt.strip()
        text = self.content_plain
        return text[:160].rsplit(" ", 1)[0] + "…" if len(text) > 160 else text

    @property
    def html(self) -> str:
        """HTML آمادهٔ نمایش (آدرس رسانه‌ها از backend فعلی)؛ در قالب: {{ post.html|safe }}"""
        from ..render import render_html

        return render_html(self.content, fallback_alt=self.title)

    # ---------------------------------------------------------------- اعتبارسنجی
    def clean(self):
        if self.status == self.Status.PUBLISHED and self.cover_id and self.cover.kind != "image":
            raise ValidationError({"cover": "تصویر شاخص باید عکس باشد."})
        if self.cover_id and self.cover.kind != "image":
            raise ValidationError({"cover": "تصویر شاخص باید عکس باشد."})

    # ---------------------------------------------------------------- ذخیره
    def _history_taken(self, candidate: str) -> bool:
        return PostSlugHistory.objects.filter(slug=candidate).exclude(post_id=self.pk or 0).exists()

    def save(self, *args, **kwargs):
        old_slug = None
        if self.pk:
            old_slug = Post.objects.filter(pk=self.pk).values_list("slug", flat=True).first()

        # خالی: post-<id> (پیش‌نویس)؛ تایپ‌شده: در صورت برخورد با -2، -3، ...
        typed = bool(self.slug)
        needs_id = assign_slug(self, prefix="post", max_length=200, extra_taken=self._history_taken)
        if typed:
            self.slug = unique_slug(Post, self.slug, exclude_pk=self.pk, max_length=200, extra_taken=self._history_taken)

        from .. import services

        self.content = services.attach_media_ids(sanitize.sanitize_html(self.content))
        self.content = sanitize.sanitize_html(self.content)
        self.content_plain = sanitize.html_to_text(self.content)
        self.word_count = sanitize.count_words(self.content_plain)

        now = timezone.now()
        if self.status == self.Status.PUBLISHED and self.published_at is None:
            self.published_at = now
        if self.status == self.Status.TRASHED:
            self.trashed_at = self.trashed_at or now
        else:
            self.trashed_at = None

        with transaction.atomic():
            super().save(*args, **kwargs)
            if needs_id:
                finish_id_slug(self, prefix="post", max_length=200, extra_taken=self._history_taken)
            if old_slug and old_slug != self.slug:
                PostSlugHistory.objects.get_or_create(slug=old_slug, defaults={"post": self})
                PostSlugHistory.objects.filter(slug=self.slug).delete()  # اسلاگ فعلی دیگر «قدیمی» نیست
            self._after_save()

    def _after_save(self):
        from .. import services

        if not self.categories.exists():
            self.categories.add(Category.get_default())
        services.sync_media(self)
        services.snapshot(self)


class PostSlugHistory(models.Model):
    """اسلاگ‌های قبلی هر نوشته؛ سایت می‌تواند آن‌ها را به آدرس جدید ریدایرکت کند."""

    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="slug_history")
    slug = models.SlugField(max_length=200, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "اسلاگ قدیمی"
        verbose_name_plural = "اسلاگ‌های قدیمی"

    def __str__(self):
        return self.slug


class PostRevision(models.Model):
    """نسخه‌های قبلی نوشته (مثل Revisions وردپرس)؛ حداکثر ۲۵ نسخهٔ آخر نگه داشته می‌شود."""

    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="revisions")
    title = models.CharField(max_length=200)
    excerpt = models.TextField(blank=True)
    content = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        verbose_name = "نسخه"
        verbose_name_plural = "نسخه‌ها"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.post_id} @ {self.created_at:%Y-%m-%d %H:%M}"
