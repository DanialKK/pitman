"""ساخت اسلاگ یکتا (پشتیبانی از حروف فارسی)."""
from django.utils.text import slugify


def make_slug(value: str, max_length: int = 150) -> str:
    """متن → اسلاگ یونیکد (حروف، عدد، خط‌تیره). مثلاً «تغذیهٔ توله» → «تغذیهٔ-توله»."""
    slug = slugify(value or "", allow_unicode=True)
    return slug[:max_length].strip("-_")


def unique_slug(model, base: str, *, instance=None, max_length: int = 150, fallback: str = "item", extra_taken=None) -> str:
    """
    اسلاگی برمی‌گرداند که در model یکتا باشد (با پسوند -2، -3، ...).
    extra_taken(candidate) -> bool برای بررسی جدول‌های دیگر (مثل تاریخچهٔ اسلاگ) است.
    """
    base = make_slug(base, max_length) or fallback
    pk = getattr(instance, "pk", None)

    def taken(candidate: str) -> bool:
        qs = model.objects.filter(slug=candidate)
        if pk:
            qs = qs.exclude(pk=pk)
        return qs.exists() or bool(extra_taken and extra_taken(candidate))

    candidate, n = base, 1
    while taken(candidate):
        n += 1
        suffix = f"-{n}"
        candidate = f"{base[: max_length - len(suffix)]}{suffix}"
    return candidate
