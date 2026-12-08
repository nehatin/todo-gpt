from django.contrib import admin
from .models import Task, TimePreset, TelegramProfile


@admin.register(TimePreset)
class TimePresetAdmin(admin.ModelAdmin):
    list_display = ("name", "duration_minutes", "sort_order", "is_active")
    list_editable = ("duration_minutes", "sort_order", "is_active")
    ordering = ("sort_order", "duration_minutes")


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    # Администратор видит задачи всех пользователей; обычные пользователи — только свои.
    list_display = ("title", "user", "duration_minutes", "preset", "is_important", "is_done", "created_at")
    list_filter = ("is_important", "is_done", "preset")
    search_fields = ("title", "description", "user__username")
    readonly_fields = ("created_at", "updated_at")


@admin.register(TelegramProfile)
class TelegramProfileAdmin(admin.ModelAdmin):
    list_display = ("telegram_id", "user", "username", "first_name", "linked_at")
    search_fields = ("telegram_id", "username", "user__username")
    readonly_fields = ("linked_at",)
