"""
Append-only, tamper-evident AuditLog model (PRD Section 5, Section 8, FR-11, FR-12, G5).
"""

import uuid
from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.documents.models import Document

GENESIS_HASH = "0" * 64


class AuditImmutabilityError(PermissionError):
    """Raised when application code attempts to modify or delete an AuditLog entry."""


class AuditLogQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise AuditImmutabilityError("AuditLog entries are append-only and cannot be updated.")

    def delete(self):
        raise AuditImmutabilityError("AuditLog entries are append-only and cannot be deleted.")


class AuditLogManager(models.Manager):
    def get_queryset(self):
        return AuditLogQuerySet(self.model, using=self._db)


class AuditLog(models.Model):
    id = models.BigAutoField(primary_key=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_events",
    )
    actor_username = models.CharField(max_length=150, blank=True, default="")
    action = models.CharField(max_length=40, db_index=True)
    document = models.ForeignKey(
        Document,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_events",
    )
    document_uuid = models.UUIDField(null=True, blank=True, db_index=True)
    timestamp = models.DateTimeField(default=timezone.now, db_index=True)
    request_id = models.UUIDField(default=uuid.uuid4)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    canonical_payload = models.TextField()
    previous_hash = models.CharField(max_length=64, default=GENESIS_HASH)
    event_hash = models.CharField(max_length=64, unique=True)

    objects = AuditLogManager()

    class Meta:
        ordering = ["-id"]
        indexes = [
            models.Index(fields=["action", "-timestamp"]),
            models.Index(fields=["actor", "-timestamp"]),
            models.Index(fields=["document", "-timestamp"]),
        ]

    def __str__(self) -> str:
        return f"[{self.id}] {self.action} by {self.actor_username or 'anonymous'}"

    def save(self, *args, **kwargs):
        if self.pk is not None and not kwargs.get("force_insert", False):
            raise AuditImmutabilityError("AuditLog entries are append-only and cannot be modified.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise AuditImmutabilityError("AuditLog entries are append-only and cannot be deleted.")
