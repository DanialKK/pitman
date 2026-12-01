from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.urls import reverse

from apps.core.models import TimeStampedModel

from ..slugs import unique_slug


class Category(TimeStampedModel):
    """دسته‌بندی نوشته‌ها (سلسله‌مراتبی مثل وردپرس): آموزش، دربارهٔ نژادها، ..."""

    name = models.CharField("نام", max_length=120)
    slug = models.SlugField("اسلاگ", max_length=150, allow_unicode=True, unique=True, blank=True,
                            help_text="بخش آدرس دسته؛ خالی بگذارید تا از نام ساخته شود.")
    description = models.TextField("توضیح", blank=True)
    parent = models.ForeignKey("self", verbose_name="دستهٔ والد", null=True, blank=True,
                               on_delete=models.PROTECT, related_name="children")
    sort_order = models.PositiveSmallIntegerField("ترتیب", default=0)
    is_default = models.BooleanField("پیش‌فرض", default=False, editable=False,
                                     help_text="نوشته‌ی بدون دسته به این دسته می‌رود؛ حذف نمی‌شود.")
    meta_title = models.CharField("عنوان سئو", max_length=70, blank=True)
    meta_description = models.CharField("توضیح سئو", max_length=200, blank=True)

    class Meta:
        verbose_name = "دسته‌بندی"
        verbose_name_plural = "دسته‌بندی‌ها"
        ordering = ["sort_order", "name"]
        constraints = [
            models.UniqueConstraint(fields=["is_default"], condition=Q(is_default=True), name="uniq_default_category"),
        ]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("blog:category_update", args=[self.pk])

    def ancestors(self):
        out, node, seen = [], self.parent, set()
        while node is not None and node.pk not in seen:
            out.append(node)
            seen.add(node.pk)
            node = node.parent
        return out[::-1]

    @property
    def path_name(self) -> str:
        return " › ".join([c.name for c in self.ancestors()] + [self.name])

    def descendant_ids(self) -> set[int]:
        found, frontier = set(), {self.pk}
        while frontier:
            kids = set(Category.objects.filter(parent_id__in=frontier).values_list("pk", flat=True)) - found
            found |= kids
            frontier = kids
        return found

    def clean(self):
        if self.parent_id:
            if self.pk and (self.parent_id == self.pk or self.parent_id in self.descendant_ids()):
                raise ValidationError({"parent": "دستهٔ والد نمی‌تواند خودِ دسته یا یکی از زیردسته‌هایش باشد."})
            if len(self.parent.ancestors()) >= 3:
                raise ValidationError({"parent": "عمق دسته‌ها حداکثر ۴ سطح است."})

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(Category, self.name, instance=self, fallback="category")
        super().save(*args, **kwargs)

    @classmethod
    def get_default(cls) -> "Category":
        obj = cls.objects.filter(is_default=True).first()
        if obj:
            return obj
        obj = cls.objects.filter(name="بدون دسته‌بندی").first() or cls(name="بدون دسته‌بندی")
        obj.is_default = True
        obj.save()
        return obj


class Tag(TimeStampedModel):
    """برچسب نوشته‌ها (مثل وردپرس)."""

    name = models.CharField("نام", max_length=80, unique=True)
    slug = models.SlugField("اسلاگ", max_length=100, allow_unicode=True, unique=True, blank=True)
    description = models.CharField("توضیح", max_length=300, blank=True)

    class Meta:
        verbose_name = "برچسب"
        verbose_name_plural = "برچسب‌ها"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(Tag, self.name, instance=self, max_length=100, fallback="tag")
        super().save(*args, **kwargs)
