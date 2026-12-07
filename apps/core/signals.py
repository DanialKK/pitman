from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import HomeCard, Sponsor


@receiver(post_delete, sender=HomeCard)
def delete_card_image(sender, instance, **kwargs):
    instance.delete_stored_file()


@receiver(post_delete, sender=Sponsor)
def delete_sponsor_image(sender, instance, **kwargs):
    instance.delete_stored_file()
