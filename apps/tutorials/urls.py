from django.urls import path

from . import views

app_name = "tutorials"
urlpatterns = [
    path("", views.TutorialListView.as_view(), name="list"),
    path("new/", views.TutorialCreateView.as_view(), name="create"),
    path("<int:pk>/", views.TutorialDetailView.as_view(), name="detail"),
    path("<int:pk>/edit/", views.TutorialUpdateView.as_view(), name="update"),
    path("<int:pk>/delete/", views.TutorialDeleteView.as_view(), name="delete"),
]
