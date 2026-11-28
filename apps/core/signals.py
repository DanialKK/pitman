from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import HomeCard


@receiver(post_delete, sender=HomeCard)
def delete_card_image(sender, instance, **kwargs):
    instance.delete_stored_file()
