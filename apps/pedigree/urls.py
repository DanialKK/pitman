from django.urls import path

from . import views

app_name = "pedigree"

urlpatterns = [
    # سگ‌ها
    path("dogs/", views.DogListView.as_view(), name="dog_list"),
    path("dogs/new/", views.DogCreateView.as_view(), name="dog_create"),
    path("dogs/<int:pk>/", views.DogDetailView.as_view(), name="dog_detail"),
    path("dogs/<int:pk>/edit/", views.DogUpdateView.as_view(), name="dog_update"),
    path("dogs/<int:pk>/delete/", views.DogDeleteView.as_view(), name="dog_delete"),
    path("dogs/<int:pk>/pedigree/", views.PedigreeChartView.as_view(), name="pedigree"),
    path("dogs/<int:pk>/qr/", views.DogQRView.as_view(), name="dog_qr"),
    path("dogs/<int:pk>/qr/<slug:fmt>/", views.DogQRImageView.as_view(), name="dog_qr_image"),
    path("dogs/<int:pk>/toggle/<slug:flag>/", views.DogToggleView.as_view(), name="dog_toggle"),
    path("sales/", views.SalesListView.as_view(), name="sales_list"),
    path("dogs/<int:dog_pk>/temperament/", views.TemperamentEditView.as_view(), name="temperament_edit"),
    path("dogs/<int:dog_pk>/media/upload/", views.MediaBulkCreateView.as_view(), name="media_upload"),
    path("dogs/<int:dog_pk>/media/<int:pk>/cover/", views.SetCoverView.as_view(), name="media_cover"),
    # رکوردهای وابسته (سلامت، رسانه، عنوان، ...)
    path("dogs/<int:dog_pk>/r/<slug:resource>/add/", views.ChildCreateView.as_view(), name="child_add"),
    path("dogs/<int:dog_pk>/r/<slug:resource>/<int:pk>/edit/", views.ChildUpdateView.as_view(), name="child_edit"),
    path("dogs/<int:dog_pk>/r/<slug:resource>/<int:pk>/delete/", views.ChildDeleteView.as_view(), name="child_delete"),
    # منوی نژادها (درخت نژاد ← زیررده ← سگ‌ها)
    path("breeds/", views.BreedBrowseView.as_view(), name="breed_browse"),
    # زایمان‌ها
    path("litters/", views.LitterListView.as_view(), name="litter_list"),
    path("litters/new/", views.LitterCreateView.as_view(), name="litter_create"),
    path("litters/<int:pk>/", views.LitterDetailView.as_view(), name="litter_detail"),
    path("litters/<int:pk>/puppies/", views.LitterPuppiesView.as_view(), name="litter_puppies"),
    path("litters/<int:pk>/edit/", views.LitterUpdateView.as_view(), name="litter_update"),
    path("litters/<int:pk>/delete/", views.LitterDeleteView.as_view(), name="litter_delete"),
    # سرپرست‌ها (صاحب سگ‌های فروخته/واگذارشده)
    path("people/", views.PersonListView.as_view(), name="person_list"),
    path("people/new/", views.PersonCreateView.as_view(), name="person_create"),
    path("people/<int:pk>/", views.PersonDetailView.as_view(), name="person_detail"),
    path("people/<int:pk>/edit/", views.PersonUpdateView.as_view(), name="person_update"),
    path("people/<int:pk>/delete/", views.PersonDeleteView.as_view(), name="person_delete"),
    # لیست‌های پایه (مدیر)
    path("lookups/", views.LookupIndexView.as_view(), name="lookup_index"),
    path("lookups/<slug:slug>/", views.LookupListView.as_view(), name="lookup_list"),
    path("lookups/<slug:slug>/new/", views.LookupCreateView.as_view(), name="lookup_create"),
    path("lookups/<slug:slug>/<int:pk>/edit/", views.LookupUpdateView.as_view(), name="lookup_update"),
    path("lookups/<slug:slug>/<int:pk>/delete/", views.LookupDeleteView.as_view(), name="lookup_delete"),
]
