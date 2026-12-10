from django.contrib import admin

from .models import Announcement, Feedback, SupportTicket


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ("user", "rating", "category", "short_message", "is_reviewed", "created_at")
    list_filter = ("rating", "category", "is_reviewed")
    list_editable = ("is_reviewed",)
    search_fields = ("message", "user__username")

    @admin.display(description="Message")
    def short_message(self, obj):
        return obj.message[:80]


@admin.register(SupportTicket)
class SupportTicketAdmin(admin.ModelAdmin):
    list_display = ("subject", "user", "status", "created_at", "updated_at")
    list_filter = ("status",)
    search_fields = ("subject", "message", "user__username")
    fields = ("user", "subject", "message", "status", "admin_reply")
    readonly_fields = ("user", "subject", "message")


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ("title", "level", "is_active", "created_at")
    list_filter = ("level", "is_active")
    list_editable = ("is_active",)
