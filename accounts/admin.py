from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin

from .models import Profile

User = get_user_model()


class ProfileInline(admin.StackedInline):
    model = Profile
    can_delete = False
    exclude = ("avatar",)  # base64 image data, not useful to edit by hand


admin.site.unregister(User)


@admin.register(User)
class GreenUserAdmin(UserAdmin):
    inlines = [ProfileInline]
    list_display = ("username", "email", "first_name", "is_staff", "is_active", "date_joined")


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "location", "experience", "created_at")
    search_fields = ("user__username", "user__email", "location")
