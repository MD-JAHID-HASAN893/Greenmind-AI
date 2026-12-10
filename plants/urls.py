from django.urls import path

from . import views

app_name = "plants"

urlpatterns = [
    path("identify/", views.identify, name="identify"),
    path("identify/<int:pk>/", views.identification_detail, name="identification_detail"),
    path("identify/<int:pk>/favorite/", views.toggle_favorite, name="toggle_favorite"),
    path("disease/", views.disease, name="disease"),
    path("disease/<int:pk>/", views.disease_detail, name="disease_detail"),
    path("reports/", views.report_list, name="report_list"),
    path("reports/new/", views.report_new, name="report_new"),
    path("reports/<int:pk>/", views.report_detail, name="report_detail"),
    path("history/", views.history, name="history"),
    path("delete/<str:kind>/<int:pk>/", views.delete_record, name="delete"),
]
