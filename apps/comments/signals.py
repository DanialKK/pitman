from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import Comment
from .targets import KINDS, content_type_for


def _remove_comments(sender, instance, **kwargs):
    """با حذف سگ یا نوشته، نظرهایش هم حذف شوند (بدون وابستگی حلقه‌ای بین اپ‌ها)."""
    ct = content_type_for(next(k for k, (path, _) in KINDS.items()
                               if path == f"{sender._meta.app_label}.{sender._meta.object_name}"))
    Comment.objects.filter(content_type=ct, object_id=instance.pk).delete()


for _path in (path for path, _ in KINDS.values()):
    _app, _model = _path.split(".")
    from django.apps import apps as _apps

    post_delete.connect(_remove_comments, sender=_apps.get_model(_app, _model), weak=False,
                        dispatch_uid=f"comments-cleanup-{_path}")
