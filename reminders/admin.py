from django.contrib import admin

from .models import Reminder


@admin.register(Reminder)
class ReminderAdmin(admin.ModelAdmin):
    list_display = ("title", "plant_name", "type", "scheduled_at", "repeat", "is_completed", "user")
    list_filter = ("type", "repeat", "is_completed")
    search_fields = ("title", "plant_name", "user__username")
