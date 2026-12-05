"""
لایه‌های ضد اسپم (بدون CAPTCHA و بدون ورود):
 1. فیلد مخفی (honeypot): ربات‌ها معمولاً همه‌ی فیلدها را پر می‌کنند.
 2. توکن امضاشده با زمان: فرم کمتر از ۴ ثانیه یا بیشتر از ۲ ساعت پیش ساخته‌شده رد می‌شود.
 3. محدودیت نرخ به‌ازای IP (ذخیره‌شده به‌صورت هش): حداکثر ۳ نظر در ۱۰ دقیقه و ۱۵ در شبانه‌روز.
 4. تشخیص محتوا با امتیاز: لینک، کلمات ممنوع، تکرار بی‌معنی، متن بدون حرف، فریاد (حروف بزرگ). امتیاز ≥ ۳ = اسپم.
 5. جلوگیری از تکرار: همان متن از همان IP در ۲۴ ساعت.
IP فقط به‌صورت هش (با SECRET_KEY) ذخیره می‌شود.
"""
from __future__ import annotations

import hashlib
import re
import time

from django.conf import settings
from django.core import signing
from django.core.cache import cache

TOKEN_SALT = "comments.form.v1"
TOKEN_MIN_AGE = 4          # ثانیه
TOKEN_MAX_AGE = 2 * 3600   # ثانیه
RATE_WINDOWS = ((600, 3), (86400, 15))  # (ثانیه، سقف تعداد)
SPAM_THRESHOLD = 3
LINK_RE = re.compile(r"(https?://|www\.|t\.me/|bit\.ly/)", re.I)
REPEAT_RE = re.compile(r"(.)\1{9,}")
_PERSIAN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


class CommentRejected(Exception):
    """پیام قابل‌نمایش به کاربر."""


class RateLimited(CommentRejected):
    pass


def client_ip(request) -> str:
    if getattr(settings, "COMMENTS_TRUST_PROXY", False):
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "") or "0.0.0.0"


def ip_hash(ip: str) -> str:
    return hashlib.sha256(f"{settings.SECRET_KEY}|{ip}".encode()).hexdigest()


def normalize_phone(value: str) -> str:
    """ارقام فارسی/عربی → لاتین؛ فقط + و رقم می‌ماند."""
    value = (value or "").translate(_PERSIAN_DIGITS).strip()
    if not value:
        return ""
    plus = "+" if value.startswith("+") else ""
    return plus + re.sub(r"\D", "", value)


def make_token() -> str:
    return signing.dumps(time.time(), salt=TOKEN_SALT)


def check_token(token: str):
    """(ok, message)"""
    if not token:
        return False, "فرم معتبر نیست؛ صفحه را دوباره باز کنید."
    try:
        issued = signing.loads(token, salt=TOKEN_SALT, max_age=TOKEN_MAX_AGE)
    except signing.SignatureExpired:
        return False, "فرم منقضی شده؛ صفحه را دوباره باز کنید."
    except signing.BadSignature:
        return False, "فرم معتبر نیست؛ صفحه را دوباره باز کنید."
    if time.time() - float(issued) < TOKEN_MIN_AGE:
        return False, "خیلی سریع ارسال شد؛ چند ثانیه صبر کنید و دوباره بفرستید."
    return True, ""


def check_rate(
    hashed: str,
    *,
    prefix: str = "comments",
    windows: tuple[tuple[int, int], ...] = RATE_WINDOWS,
    message: str = "تعداد نظرهای شما زیاد است؛ کمی بعد دوباره تلاش کنید.",
) -> None:
    """هر تلاش را می‌شمارد؛ اگر از سقف گذشته باشد RateLimited."""
    for window, limit in windows:
        key = f"{prefix}:rate:{window}:{hashed}"
        cache.add(key, 0, window)
        try:
            count = cache.incr(key)
        except ValueError:
            cache.set(key, 1, window)
            count = 1
        if count > limit:
            raise RateLimited(message)


def score(body: str, keywords: list[str]) -> tuple[int, list[str]]:
    points, reasons = 0, []
    links = len(LINK_RE.findall(body))
    if links:
        points += 2
        reasons.append("لینک")
    if links >= 3:
        points += 3
        reasons.append("لینک زیاد")
    lowered = body.casefold()
    for word in keywords:
        if word and word.casefold() in lowered:
            points += 3
            reasons.append(f"کلمهٔ ممنوع: {word}")
    if REPEAT_RE.search(body):
        points += 2
        reasons.append("تکرار بی‌معنی حروف")
    letters = [c for c in body if c.isalpha()]
    if not letters:
        points += 3
        reasons.append("بدون حرف")
    elif len(body) > 20 and sum(c.isupper() for c in letters) / len(letters) > 0.7:
        points += 1
        reasons.append("متن فریادگونه")
    return points, reasons
