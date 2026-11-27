from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import DogMedia, DogOwnership


@receiver(post_delete, sender=DogMedia)
def delete_media_file(sender, instance, **kwargs):
    """با حذف رکورد، فایلش هم از backend واقعی (S3 یا محلی) پاک شود."""
    instance.delete_stored_file()


@receiver(post_delete, sender=DogOwnership)
def restore_status_after_ownership_delete(sender, instance, **kwargs):
    """اگر سرپرست فعلی (فروش/واگذاری) حذف شد و دیگری نیست، سگ به «در مجموعه» برگردد."""
    if instance.to_date is None:
        DogOwnership.restore_status_if_returned(instance.dog_id)
