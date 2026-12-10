from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "GreenMind AI admin"
admin.site.site_title = "GreenMind AI admin"
admin.site.index_title = "Manage users, plants and support"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("plants/", include("plants.urls")),
    path("chat/", include("chatbot.urls")),
    path("reminders/", include("reminders.urls")),
    path("nurseries/", include("nursery.urls")),
    path("", include("support.urls")),
    path("", include("core.urls")),
]
