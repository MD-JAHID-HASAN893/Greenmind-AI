from django.urls import path

from . import views

app_name = "support"

urlpatterns = [
    path("feedback/", views.feedback, name="feedback"),
    path("help/", views.tickets, name="tickets"),
    path("help/<int:pk>/", views.ticket_detail, name="ticket_detail"),
    path("announcements/", views.announcements, name="announcements"),
]
