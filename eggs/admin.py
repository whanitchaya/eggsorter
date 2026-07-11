from django.contrib import admin
from django.db.models import Count

from .models import ChickenCoop, Egg, ImportBatch, Profile


@admin.register(ChickenCoop)
class ChickenCoopAdmin(admin.ModelAdmin):
    list_display = ("name", "egg_count", "max_capacity", "description")
    search_fields = ("name",)

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(egg_total=Count("eggs"))

    @admin.display(description="จำนวนไข่")
    def egg_count(self, obj):
        return obj.egg_total


@admin.register(Egg)
class EggAdmin(admin.ModelAdmin):
    list_display = ("code", "coop", "size", "created_at")
    list_filter = ("size", "coop")
    search_fields = ("code", "coop__name")
    ordering = ("-created_at",)
    list_select_related = ("coop",)


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "fullname", "coop_number")
    list_filter = ("coop_number",)
    search_fields = ("user__username", "fullname")


@admin.register(ImportBatch)
class ImportBatchAdmin(admin.ModelAdmin):
    list_display = (
        "source_name",
        "status",
        "total_rows",
        "created_count",
        "skipped_count",
        "error_count",
        "imported_at",
    )
    list_filter = ("status", "imported_at")
    search_fields = ("source_name", "notes")
    readonly_fields = (
        "source_name",
        "status",
        "total_rows",
        "created_count",
        "skipped_count",
        "error_count",
        "notes",
        "imported_at",
    )
