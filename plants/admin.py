from django.contrib import admin
from django.utils.html import format_html

from .models import CareReport, DiseaseScan, Identification


class ThumbMixin:
    @admin.display(description="Photo")
    def thumb(self, obj):
        if not obj.image:
            return "-"
        return format_html('<img src="{}" style="height:48px;border-radius:6px">', obj.image)


@admin.register(Identification)
class IdentificationAdmin(ThumbMixin, admin.ModelAdmin):
    list_display = ("thumb", "plant_name", "scientific_name", "confidence", "is_healthy", "user", "created_at")
    list_filter = ("is_healthy", "is_favorite", "created_at")
    search_fields = ("plant_name", "scientific_name", "user__username")
    readonly_fields = ("thumb",)


@admin.register(DiseaseScan)
class DiseaseScanAdmin(ThumbMixin, admin.ModelAdmin):
    list_display = ("thumb", "disease_name", "confidence", "is_healthy", "user", "created_at")
    list_filter = ("is_healthy", "created_at")
    search_fields = ("disease_name", "user__username")
    readonly_fields = ("thumb",)


@admin.register(CareReport)
class CareReportAdmin(ThumbMixin, admin.ModelAdmin):
    list_display = ("thumb", "plant_name", "health_status", "health_score", "user", "created_at")
    list_filter = ("health_status", "created_at")
    search_fields = ("plant_name", "scientific_name", "user__username")
    readonly_fields = ("thumb",)
