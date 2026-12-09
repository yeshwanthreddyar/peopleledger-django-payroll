from django.contrib import admin
from django.contrib.admin.models import LogEntry

from .models import AuditEvent

class SuperuserReadOnlyAdmin(admin.ModelAdmin):
    actions = None
    show_full_result_count = False
    list_per_page = 50

    def has_module_permission(self, request):
        return self.has_view_permission(request)

    def has_view_permission(self, request, obj=None):
        return request.user.is_active and request.user.is_superuser

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

@admin.register(AuditEvent)
class AuditEventAdmin(SuperuserReadOnlyAdmin):
    list_display = ("occurred_at", "kind", "actor_id", "method", "route", "status_code")
    list_filter = ("kind", "method", "status_code")
    search_fields = ("route", "=actor_id")
    date_hierarchy = "occurred_at"

@admin.register(LogEntry)
class ChangeLogAdmin(SuperuserReadOnlyAdmin):
    list_display = ("action_time", "user", "content_type", "object_id", "action_flag")
    list_filter = ("action_flag", "content_type")
    date_hierarchy = "action_time"
    exclude = ("object_repr", "change_message")
