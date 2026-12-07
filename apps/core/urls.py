from django.urls import path

from . import views, views_faq

app_name = "core"
urlpatterns = [
    path("", views.HomeView.as_view(), name="home"),
    path("dashboard/", views.DashboardView.as_view(), name="dashboard"),
    path("settings/", views.KennelSettingsView.as_view(), name="settings"),
    path("settings/cards/new/", views.HomeCardCreateView.as_view(), name="card_create"),
    path("settings/cards/<int:pk>/edit/", views.HomeCardUpdateView.as_view(), name="card_update"),
    path("settings/cards/<int:pk>/delete/", views.HomeCardDeleteView.as_view(), name="card_delete"),
    path("settings/sponsors/new/", views.SponsorCreateView.as_view(), name="sponsor_create"),
    path("settings/sponsors/<int:pk>/edit/", views.SponsorUpdateView.as_view(), name="sponsor_update"),
    path("settings/sponsors/<int:pk>/delete/", views.SponsorDeleteView.as_view(), name="sponsor_delete"),
    path("settings/counters/new/", views.HomeCounterCreateView.as_view(), name="counter_create"),
    path("settings/counters/<int:pk>/edit/", views.HomeCounterUpdateView.as_view(), name="counter_update"),
    path("settings/counters/<int:pk>/delete/", views.HomeCounterDeleteView.as_view(), name="counter_delete"),
    # سوال و جواب (صفحهٔ اصلی / زیررده / نوشته)
    path("faq/<str:kind>/<int:parent_pk>/", views_faq.FAQManageView.as_view(), name="faq_manage"),
    path("faq/<str:kind>/item/<int:pk>/", views_faq.FAQEditView.as_view(), name="faq_edit"),
    path("faq/<str:kind>/item/<int:pk>/delete/", views_faq.FAQDeleteView.as_view(), name="faq_delete"),
]
