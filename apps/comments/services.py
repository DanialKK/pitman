"""منطق نظرات (بدون وابستگی به ویو). ثبت عمومی، مدیریت پنل، و کوئری نمایش."""
from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from . import spam
from .models import BlockedKeyword, Comment
from .targets import content_type_for


def pending_count() -> int:
    return Comment.objects.filter(status=Comment.Status.PENDING).count()


def approved_for(target):
    """فقط نظرهای تأییدشده (تنها چیزی که بازدیدکننده می‌بیند)."""
    from django.contrib.contenttypes.models import ContentType

    ct = ContentType.objects.get_for_model(target)
    return Comment.objects.filter(content_type=ct, object_id=target.pk, status=Comment.Status.APPROVED) \
        .order_by("created_at", "id")


def create_public(target, data: dict, *, token: str, ip: str) -> Comment:
    """ثبت نظر بدون ورود. در خطای قابل‌نمایش CommentRejected؛ اسپم‌ها بی‌صدا ذخیره می‌شوند."""
    ok, message = spam.check_token(token)
    if not ok:
        raise spam.CommentRejected(message)
    hashed = spam.ip_hash(ip)
    spam.check_rate(hashed)

    body = data["body"].strip()
    since = timezone.now() - timedelta(hours=24)
    if Comment.objects.filter(ip_hash=hashed, body=body, created_at__gte=since).exists():
        raise spam.CommentRejected("این نظر قبلاً ثبت شده است.")

    keywords = list(BlockedKeyword.objects.filter(is_active=True).values_list("word", flat=True))
    points, reasons = spam.score(body, keywords)
    honeypot = bool(data.get("website"))
    if honeypot:
        points += 10
        reasons.insert(0, "فیلد مخفی پر شده")

    if points >= spam.SPAM_THRESHOLD:
        status = Comment.Status.SPAM
    elif getattr(settings, "COMMENTS_AUTO_APPROVE", False) and not reasons:
        status = Comment.Status.APPROVED
    else:
        status = Comment.Status.PENDING

    return Comment.objects.create(
        content_type=content_type_for(_kind_for_obj(target)),
        object_id=target.pk,
        name=data["name"].strip(),
        email=(data.get("email") or "").strip(),
        phone=spam.normalize_phone(data.get("phone") or ""),
        body=body,
        status=status,
        spam_score=points,
        spam_reasons=", ".join(reasons)[:300],
        ip_hash=hashed,
        approved_at=timezone.now() if status == Comment.Status.APPROVED else None,
    )


def _kind_for_obj(obj):
    from .targets import KINDS

    label = f"{obj._meta.app_label}.{obj._meta.object_name}"
    for kind, (path, _) in KINDS.items():
        if path == label:
            return kind
    raise ValueError("این موجودیت نظر نمی‌گیرد.")


def moderate(comment: Comment, action: str, user=None) -> None:
    mapping = {
        "approve": Comment.Status.APPROVED,
        "reject": Comment.Status.REJECTED,
        "spam": Comment.Status.SPAM,
        "pending": Comment.Status.PENDING,
    }
    if action not in mapping:
        raise ValueError(action)
    comment.status = mapping[action]
    comment.moderated_by = user
    comment.approved_at = timezone.now() if action == "approve" else None
    comment.save()


def set_reply(comment: Comment, text: str, user=None) -> None:
    text = (text or "").strip()
    if text != comment.admin_reply:
        comment.admin_reply = text
        comment.replied_at = timezone.now() if text else None
        comment.moderated_by = user
        comment.save(update_fields=["admin_reply", "replied_at", "moderated_by", "updated_at"])
