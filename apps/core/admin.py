from django.contrib import admin

from .models import HomeCard, HomeCounter, KennelSettings


@admin.register(KennelSettings)
class KennelSettingsAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return not KennelSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(HomeCard)
class HomeCardAdmin(admin.ModelAdmin):
    list_display = ("title", "sort_order", "is_active")


@admin.register(HomeCounter)
class HomeCounterAdmin(admin.ModelAdmin):
    list_display = ("title", "number", "suffix", "sort_order", "is_active")
