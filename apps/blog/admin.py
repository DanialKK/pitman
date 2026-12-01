from django.contrib import admin

from .models import Category, Media, Post, PostRevision, PostSlugHistory, Tag


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ("title", "status", "published_at", "author")
    list_filter = ("status", "categories")
    search_fields = ("title", "slug", "content_plain")


admin.site.register([Category, Tag, Media, PostRevision, PostSlugHistory])
