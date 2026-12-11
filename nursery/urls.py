from django.urls import path

from . import views

app_name = "nursery"

urlpatterns = [
    path("", views.nearby, name="nearby"),
    path("search/", views.search, name="search"),
]
