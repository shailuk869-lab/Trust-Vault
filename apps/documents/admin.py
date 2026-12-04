from django.contrib import admin
from apps.documents.models import Document


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ("original_filename", "owner", "content_type", "size_bytes", "status", "created_at")
    list_filter = ("status", "content_type", "created_at")
    search_fields = ("original_filename", "owner__username", "id")
    readonly_fields = ("id", "storage_key", "checksum", "created_at", "deleted_at")
