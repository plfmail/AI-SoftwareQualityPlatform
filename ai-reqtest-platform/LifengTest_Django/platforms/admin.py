from django.contrib import admin
from .models import PlatformConfig, ProjectPlatformBinding


@admin.register(PlatformConfig)
class PlatformConfigAdmin(admin.ModelAdmin):
    list_display = ["name", "platform_type", "base_url", "is_active", "updated_at"]
    list_filter = ["platform_type", "is_active"]
    search_fields = ["name", "base_url"]
    readonly_fields = ["created_at", "updated_at"]


@admin.register(ProjectPlatformBinding)
class ProjectPlatformBindingAdmin(admin.ModelAdmin):
    list_display = ["project", "platform", "external_project_id", "external_env", "is_active"]
    list_filter = ["platform__platform_type", "is_active"]
    search_fields = ["project__name", "platform__name"]
    readonly_fields = ["created_at", "updated_at"]
    autocomplete_fields = ["project", "platform"]
