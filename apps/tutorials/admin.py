from django.contrib import admin

from .models import Tutorial


@admin.register(Tutorial)
class TutorialAdmin(admin.ModelAdmin):
    list_display = ("title", "published_on", "is_published")
    list_filter = ("is_published",)
    search_fields = ("title", "description")
