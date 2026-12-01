from django.urls import path

from . import views

app_name = "blog"

urlpatterns = [
    # نوشته‌ها
    path("", views.PostListView.as_view(), name="post_list"),
    path("new/", views.PostCreateView.as_view(), name="post_create"),
    path("bulk/", views.PostBulkView.as_view(), name="post_bulk"),
    path("empty-trash/", views.PostEmptyTrashView.as_view(), name="post_empty_trash"),
    path("<int:pk>/", views.PostDetailView.as_view(), name="post_detail"),
    path("<int:pk>/edit/", views.PostUpdateView.as_view(), name="post_update"),
    path("<int:pk>/trash/", views.PostTrashView.as_view(), name="post_trash"),
    path("<int:pk>/restore/", views.PostRestoreView.as_view(), name="post_restore"),
    path("<int:pk>/delete/", views.PostDeleteView.as_view(), name="post_delete"),
    path("<int:pk>/revisions/", views.PostRevisionsView.as_view(), name="post_revisions"),
    path("<int:pk>/revisions/<int:rev_pk>/restore/", views.PostRevisionRestoreView.as_view(), name="post_revision_restore"),
    # دسته‌ها و برچسب‌ها
    path("categories/", views.CategoryListView.as_view(), name="category_list"),
    path("categories/new/", views.CategoryCreateView.as_view(), name="category_create"),
    path("categories/<int:pk>/edit/", views.CategoryUpdateView.as_view(), name="category_update"),
    path("categories/<int:pk>/delete/", views.CategoryDeleteView.as_view(), name="category_delete"),
    path("tags/", views.TagListView.as_view(), name="tag_list"),
    path("tags/new/", views.TagCreateView.as_view(), name="tag_create"),
    path("tags/<int:pk>/edit/", views.TagUpdateView.as_view(), name="tag_update"),
    path("tags/<int:pk>/delete/", views.TagDeleteView.as_view(), name="tag_delete"),
    # کتابخانهٔ رسانه
    path("media/", views.MediaListView.as_view(), name="media_list"),
    path("media/upload/", views.MediaUploadView.as_view(), name="media_upload"),
    path("media/<int:pk>/edit/", views.MediaUpdateView.as_view(), name="media_update"),
    path("media/<int:pk>/delete/", views.MediaDeleteView.as_view(), name="media_delete"),
    # API ویرایشگر
    path("api/media/upload/", views.MediaUploadApiView.as_view(), name="api_media_upload"),
    path("api/media/browse/", views.MediaBrowseApiView.as_view(), name="api_media_browse"),
    path("api/embed/", views.EmbedResolveApiView.as_view(), name="api_embed"),
    path("api/category/", views.CategoryQuickAddApiView.as_view(), name="api_category"),
]
