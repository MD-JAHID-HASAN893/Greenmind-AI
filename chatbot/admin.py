from django.contrib import admin

from .models import ChatMessage


@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    list_display = ("user", "role", "short_text", "created_at")
    list_filter = ("role", "created_at")
    search_fields = ("text", "user__username")

    @admin.display(description="Message")
    def short_text(self, obj):
        return obj.text[:80]
