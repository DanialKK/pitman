"""کد شناسایی یکتای سگ (برای استعلام عمومی و QR)."""
import re
import secrets

# حرف‌های هم‌شکل (0/O، 1/I/L، 5/S، 8/B) و Z حذف شده‌اند تا خواندن و تایپ کد اشتباه نشود
ALPHABET = "ACDEFGHJKMNPQRTUVWXY234679"
CODE_LENGTH = 8
_SEPARATORS = re.compile(r"[\s\-_.‐‑–—\u200c\u200f\u200e]+")


def _random_code() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))


def generate_unique_code(exists=None) -> str:
    """کدی می‌سازد که هنوز برای هیچ سگی استفاده نشده است."""
    if exists is None:
        from apps.pedigree.models import Dog

        def exists(code):
            return Dog.objects.filter(code=code).exists()

    for _ in range(50):
        code = _random_code()
        if not exists(code):
            return code
    raise RuntimeError("ساخت کد یکتا ممکن نشد.")  # عملاً هرگز: حدود ۲۰۰ میلیارد کد ممکن است


def format_code(code: str) -> str:
    code = code or ""
    return f"{code[:4]}-{code[4:]}" if len(code) == CODE_LENGTH else code


_PERSIAN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def normalize_code(raw: str) -> str | None:
    """
    ورودی کاربر را به شکل ذخیره‌شده برمی‌گرداند: حروف بزرگ، بدون فاصله و خط‌تیره، ارقام فارسی → انگلیسی.
    اگر شکلش کد معتبر نباشد None برمی‌گرداند (بدون هیچ کوئری به دیتابیس).
    """
    cleaned = _SEPARATORS.sub("", (raw or "").translate(_PERSIAN_DIGITS)).upper()
    if len(cleaned) != CODE_LENGTH or any(ch not in ALPHABET for ch in cleaned):
        return None
    return cleaned
