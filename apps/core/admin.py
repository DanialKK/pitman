from django.contrib import admin

from .models import KennelSettings


@admin.register(KennelSettings)
class KennelSettingsAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return not KennelSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False
