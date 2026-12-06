"""اسلاگ پایدار برای نژاد، زیررده و سگ (یک‌بار هنگام ساخت؛ با ویرایش نام عوض نمی‌شود)."""
import secrets
import string

from django.utils.text import slugify

_ALPHABET = string.ascii_lowercase + string.digits


def base_slug(value: str, fallback: str, max_length: int = 100) -> str:
    """متن → اسلاگ یونیکد. اسلاگِ فقط‌عددی پیشوند می‌گیرد تا با مسیرهای قدیمی /breeds/3/ قاطی نشود."""
    slug = slugify(value or "", allow_unicode=True)[:max_length].strip("-_") or fallback
    return f"n-{slug}" if slug.isdigit() else slug


def unique_scoped_slug(model, value: str, *, fallback: str, max_length: int = 100, **scope) -> str:
    """اسلاگ یکتا در model (و در محدودهٔ scope، مثلاً breed=...) با پسوند -2، -3، ..."""
    base = base_slug(value, fallback, max_length)
    candidate, n = base, 1
    while model.objects.filter(slug=candidate, **scope).exists():
        n += 1
        suffix = f"-{n}"
        candidate = f"{base[: max_length - len(suffix)]}{suffix}"
    return candidate


def dog_slug(model, name: str, max_length: int = 100) -> str:
    """نام + پسوند کوتاه تصادفی (۴ حرف) تا سگ‌های هم‌نام هرگز برخورد نکنند."""
    base = base_slug(name, "dog", max_length - 5).rstrip("-")
    while True:
        candidate = f"{base}-{''.join(secrets.choice(_ALPHABET) for _ in range(4))}"
        if not model.objects.filter(slug=candidate).exists():
            return candidate
