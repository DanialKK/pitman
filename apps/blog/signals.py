from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import Media


@receiver(post_delete, sender=Media)
def delete_media_file(sender, instance, **kwargs):
    """با حذف رکورد، فایلش هم از backend واقعی (S3 یا محلی) پاک شود."""
    instance.delete_stored_file()
