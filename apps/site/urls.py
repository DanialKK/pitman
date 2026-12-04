from django.urls import path

from . import views

app_name = "site"
urlpatterns = [
    path("", views.HomeView.as_view(), name="home"),
    path("about/", views.AboutView.as_view(), name="about"),
    path("contact/", views.ContactView.as_view(), name="contact"),
    path("breeds/<int:pk>/", views.BreedDetailView.as_view(), name="breed_detail"),
    path("breeds/<int:breed_pk>/varieties/<int:pk>/", views.VarietyDetailView.as_view(), name="variety_detail"),
    path("track/", views.TrackView.as_view(), name="track"),
    path("track/<str:code>/", views.TrackDetailView.as_view(), name="track_detail"),
    path("dog/<int:pk>/", views.DogDetailView.as_view(), name="dog_detail"),
    path("articles/", views.BlogListView.as_view(), name="blog_list"),
    path("articles/menu-posts/", views.MenuBlogPostsView.as_view(), name="menu_blog_posts"),
    path("articles/category/<str:slug>/", views.BlogListView.as_view(), name="blog_category"),
    path("articles/<str:slug>/", views.BlogDetailView.as_view(), name="post_detail"),
]
