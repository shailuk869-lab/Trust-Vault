from django.contrib import admin
from apps.audit.models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    """Read-only admin view enforcing append-only audit controls (FR-12, G5)."""

    list_display = ("id", "timestamp", "action", "actor_username", "document_uuid", "event_hash")
    list_filter = ("action", "timestamp")
    search_fields = ("actor_username", "document_uuid", "event_hash")
    readonly_fields = (
        "id",
        "actor",
        "actor_username",
        "action",
        "document",
        "document_uuid",
        "timestamp",
        "request_id",
        "ip_address",
        "metadata",
        "canonical_payload",
        "previous_hash",
        "event_hash",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
