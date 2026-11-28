from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import Tutorial


@receiver(post_delete, sender=Tutorial)
def delete_tutorial_video(sender, instance, **kwargs):
    instance.delete_stored_file()
