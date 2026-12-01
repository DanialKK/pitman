from django.db.models.signals import pre_delete
from django.dispatch import receiver

from apps.pedigree.models import Litter

from .models import Mating


@receiver(pre_delete, sender=Litter)
def reopen_mating_when_litter_deleted(sender, instance, **kwargs):
    """اگر زایمانِ وصل‌شده به یک جفت‌گیری حذف شود، نتیجهٔ آن جفت‌گیری دوباره «در انتظار» می‌شود."""
    Mating.objects.filter(litter_id=instance.pk, status=Mating.Status.LITTER).update(status=Mating.Status.PENDING)
