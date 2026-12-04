from django.contrib import admin
from apps.sharing.models import DocumentPermission


@admin.register(DocumentPermission)
class DocumentPermissionAdmin(admin.ModelAdmin):
    list_display = ("document", "user", "permission", "granted_by", "created_at")
    list_filter = ("permission", "created_at")
    search_fields = ("document__original_filename", "user__username", "granted_by__username")
