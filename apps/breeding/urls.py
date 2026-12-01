from django.urls import path

from . import views

app_name = "breeding"
urlpatterns = [
    path("", views.MatingListView.as_view(), name="mating_list"),
    path("new/", views.MatingCreateView.as_view(), name="mating_create"),
    path("check/", views.MatingCheckView.as_view(), name="mating_check"),
    path("<int:pk>/", views.MatingDetailView.as_view(), name="mating_detail"),
    path("<int:pk>/status/", views.MatingStatusView.as_view(), name="mating_status"),
    path("<int:pk>/edit/", views.MatingUpdateView.as_view(), name="mating_update"),
    path("<int:pk>/delete/", views.MatingDeleteView.as_view(), name="mating_delete"),
]
