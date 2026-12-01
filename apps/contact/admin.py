from django.contrib import admin

from .models import ContactMessage


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "subject", "source", "is_read", "is_handled", "created_at")
    list_filter = ("is_read", "is_handled", "source")
    search_fields = ("name", "phone", "email", "message")
