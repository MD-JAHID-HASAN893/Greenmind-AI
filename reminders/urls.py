from django.urls import path

from . import views

app_name = "reminders"

urlpatterns = [
    path("", views.reminder_list, name="list"),
    path("new/", views.reminder_form, name="new"),
    path("<int:pk>/edit/", views.reminder_form, name="edit"),
    path("<int:pk>/done/", views.complete, name="complete"),
    path("<int:pk>/delete/", views.delete, name="delete"),
    path("due.json", views.due_json, name="due_json"),
    path("push/key/", views.push_key, name="push_key"),
    path("push/subscribe/", views.push_subscribe, name="push_subscribe"),
    path("push/unsubscribe/", views.push_unsubscribe, name="push_unsubscribe"),
    path("cron/", views.cron, name="cron"),
]
