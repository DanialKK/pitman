from django.urls import path

from . import views

app_name = "contact"
urlpatterns = [
    path("", views.MessageListView.as_view(), name="message_list"),
    path("<int:pk>/", views.MessageDetailView.as_view(), name="message_detail"),
    path("<int:pk>/action/", views.MessageActionView.as_view(), name="message_action"),
    path("<int:pk>/delete/", views.MessageDeleteView.as_view(), name="message_delete"),
]
