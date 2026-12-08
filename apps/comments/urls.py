from django.urls import include, path

from . import views

app_name = "comments"

# Moderation screens (login required); mounted under /panel/comments/.
panel_patterns = [
    path("", views.CommentListView.as_view(), name="list"),
    path("new/", views.CommentCreateView.as_view(), name="create"),
    path("<int:pk>/edit/", views.CommentUpdateView.as_view(), name="update"),
    path("<int:pk>/delete/", views.CommentDeleteView.as_view(), name="delete"),
    path("<int:pk>/action/", views.CommentActionView.as_view(), name="action"),
    path("blocked/", views.BlockedListView.as_view(), name="blocked_list"),
    path("blocked/new/", views.BlockedCreateView.as_view(), name="blocked_create"),
    path("blocked/<int:pk>/edit/", views.BlockedUpdateView.as_view(), name="blocked_update"),
    path("blocked/<int:pk>/delete/", views.BlockedDeleteView.as_view(), name="blocked_delete"),
]

# Included at the site root: the public submit (no login, kind = dog | post) keeps its address.
urlpatterns = [
    path("comments/submit/<str:kind>/<int:pk>/", views.CommentSubmitView.as_view(), name="submit"),
    path("panel/comments/", include(panel_patterns)),
]
