"""اسلاگ انگلیسی (حروف کوچک، عدد، خط تیره) برای نژاد، زیررده، سگ و بلاگ."""
import re
import secrets

from django import forms
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.text import slugify

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SLUG_HELP = "فقط حروف انگلیسی کوچک، عدد و خط تیره"
SLUG_INVALID = "اسلاگ فقط می‌تواند حروف انگلیسی کوچک، عدد و خط تیره داشته باشد (مثلاً pit-bull)."
SLUG_UNIQUE = "این اسلاگ قبلاً استفاده شده است؛ اسلاگ دیگری بنویسید."
RESERVED_BREED_SLUGS = {"dog"}  # /our-dogs/dog/<slug>/ پروفایل سگ است


def validate_english_slug(value):
    if not SLUG_RE.match(value or ""):
        raise ValidationError(SLUG_INVALID, code="invalid_slug")


def validate_breed_slug(value):
    if value in RESERVED_BREED_SLUGS:
        raise ValidationError("این اسلاگ برای آدرس‌های سایت رزرو شده است؛ اسلاگ دیگری بنویسید.", code="reserved_slug")


def normalize_slug(value) -> str:
    """حروف کوچک، فاصله → خط تیره، خط‌تیرهٔ تکراری و کناری حذف می‌شود. (بقیهٔ نویسه‌ها را دست نمی‌زند.)"""
    value = re.sub(r"\s+", "-", str(value or "").strip().lower())
    return re.sub(r"-{2,}", "-", value).strip("-")


def ascii_slug(value, max_length: int = 100) -> str:
    """متن → اسلاگ فقط‌ASCII؛ نویسه‌های غیرانگلیسی حذف می‌شوند (متن فارسی → خالی)."""
    slug = slugify(str(value or "")).replace("_", "-")
    return normalize_slug(slug)[:max_length].strip("-")


class EnglishSlugFormField(forms.CharField):
    """فیلد فرم اسلاگ: ورودی را نرمال می‌کند و حروف غیرانگلیسی را رد می‌کند."""

    def __init__(self, *args, allow_unicode=False, **kwargs):  # SlugField.formfield() این آرگومان را می‌فرستد
        super().__init__(*args, **kwargs)

    def to_python(self, value):
        return normalize_slug(super().to_python(value))


class EnglishSlugField(models.SlugField):
    """اسلاگ انگلیسی ویرایش‌پذیر؛ خالی یعنی هنگام ساخت خودکار پر می‌شود."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("blank", True)
        kwargs.setdefault("help_text", SLUG_HELP)
        kwargs.setdefault("error_messages", {"unique": SLUG_UNIQUE})
        kwargs.setdefault("validators", [validate_english_slug])
        super().__init__(*args, **kwargs)

    def formfield(self, **kwargs):
        kwargs.setdefault("form_class", EnglishSlugFormField)
        kwargs.setdefault("widget", forms.TextInput(attrs={"dir": "ltr", "lang": "en", "placeholder": "pit-bull"}))
        return super().formfield(**kwargs)


def unique_slug(model, base: str, *, exclude_pk=None, max_length: int = 100, extra_taken=None, **scope) -> str:
    """base یا base-2، base-3، ... که در model (و محدودهٔ scope) یکتا باشد. extra_taken(candidate) برای جدول‌های دیگر."""
    base = base[:max_length].strip("-")

    def taken(candidate: str) -> bool:
        qs = model.objects.filter(slug=candidate, **scope)
        if exclude_pk:
            qs = qs.exclude(pk=exclude_pk)
        return qs.exists() or bool(extra_taken and extra_taken(candidate))

    candidate, n = base, 1
    while taken(candidate):
        n += 1
        suffix = f"-{n}"
        candidate = f"{base[: max_length - len(suffix)]}{suffix}"
    return candidate


def assign_slug(instance, *, prefix: str, source: str = "", max_length: int = 100, reserved=(), extra_taken=None,
                **scope) -> bool:
    """
    پیش از save() صدا زده می‌شود و فقط وقتی اسلاگ خالی است کار می‌کند (اسلاگ با تغییر نام عوض نمی‌شود).
    از source (ASCII) می‌سازد، وگرنه <prefix>-<id>. اگر id هنوز نیست، موقتاً جای‌نگهدار می‌گذارد و True
    برمی‌گرداند؛ بعد از save باید finish_id_slug صدا زده شود.
    """
    if instance.slug:
        return False
    model = type(instance)
    base = ascii_slug(source, max_length)
    if base and base not in reserved:
        instance.slug = unique_slug(model, base, exclude_pk=instance.pk, max_length=max_length,
                                    extra_taken=extra_taken, **scope)
        return False
    if instance.pk:
        instance.slug = unique_slug(model, f"{prefix}-{instance.pk}", exclude_pk=instance.pk,
                                    max_length=max_length, extra_taken=extra_taken, **scope)
        return False
    instance.slug = f"tmp-{secrets.token_hex(8)}"
    return True


def finish_id_slug(instance, *, prefix: str, max_length: int = 100, extra_taken=None, **scope) -> None:
    model = type(instance)
    slug = unique_slug(model, f"{prefix}-{instance.pk}", exclude_pk=instance.pk, max_length=max_length,
                       extra_taken=extra_taken, **scope)
    model.objects.filter(pk=instance.pk).update(slug=slug)
    instance.slug = slug
