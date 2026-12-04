"""
Document sharing & permission model (PRD Section 8, FR-05, FR-06, FR-09).
"""

from django.conf import settings
from django.db import models

from apps.documents.models import Document


class DocumentPermission(models.Model):
    class PermissionLevel(models.TextChoices):
        VIEW = "VIEW", "View Only"
        DOWNLOAD = "DOWNLOAD", "View & Download"

    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name="permissions",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="document_permissions",
    )
    permission = models.CharField(
        max_length=16,
        choices=PermissionLevel.choices,
        default=PermissionLevel.VIEW,
    )
    granted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="granted_permissions",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["document", "user"],
                name="unique_document_recipient",
            )
        ]
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "document"]),
        ]

    def __str__(self) -> str:
        return f"{self.document_id} -> {self.user} ({self.permission})"
