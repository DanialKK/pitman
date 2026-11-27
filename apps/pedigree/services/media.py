"""ساخت دسته‌ای رسانهٔ سگ از فایل‌های آپلودی و لینک‌ها (قابل استفادهٔ مجدد برای API بعدی)."""
import logging

from django.core.exceptions import ValidationError
from django.db import transaction

from ..models import DogMedia
from ..models.media import guess_kind

logger = logging.getLogger(__name__)


def create_media_batch(dog, files=(), links=(), caption="", taken_on=None):
    """
    همه‌یا‌هیچ: اول همه‌ی موارد اعتبارسنجی می‌شوند؛ اگر حتی یکی خطا داشت، چیزی ذخیره نمی‌شود
    و ValidationError با فهرست خطاها برمی‌گردد.
    اولین عکس، در صورت نداشتن عکس اصلی، عکس اصلی سگ می‌شود.
    """
    objs, errors = [], []
    for f in files:
        objs.append((f.name, DogMedia(dog=dog, kind=guess_kind(f.name), file=f, caption=caption, taken_on=taken_on)))
    for url in links:
        objs.append((url, DogMedia(dog=dog, kind=guess_kind(url), url=url, caption=caption, taken_on=taken_on)))

    for label, obj in objs:
        try:
            obj.full_clean(exclude=["dog"])
        except ValidationError as exc:
            errors.append(f"{label}: " + " ".join(exc.messages))
    if errors:
        raise ValidationError(errors)

    has_cover = dog.media.filter(is_cover=True).exists()
    saved = []
    try:
        with transaction.atomic():
            for _, obj in objs:
                if not has_cover and obj.kind == DogMedia.Kind.PHOTO:
                    obj.is_cover = True
                    has_cover = True
                obj.save()
                saved.append(obj)
    except Exception:
        # رکوردها rollback شده‌اند؛ فایل‌هایی که قبلاً آپلود شده‌اند را هم پاک کن
        for obj in saved:
            obj.delete_stored_file()
        raise
    return [obj for _, obj in objs]
