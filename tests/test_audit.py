import tempfile
from io import StringIO
from pathlib import Path
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import CommandError, call_command
from django.db import DatabaseError, connection
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.audit.models import AuditImmutabilityError, AuditLog
from apps.audit.services import verify_audit_chain
from apps.documents.models import Document
from apps.sharing.models import DocumentPermission

User = get_user_model()


class AuditTrailIntegrityTests(TestCase):
    """Phase 6 tests covering FR-11, FR-12, G5, SEC-08, SEC-09."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.anchor_path = Path(self.temp_dir.name) / "audit_anchor.json"
        self.override = override_settings(
            PRIVATE_STORAGE_ROOT=Path(self.temp_dir.name),
            AUDIT_ANCHOR_FILE=self.anchor_path,
        )
        self.override.enable()
        self.addCleanup(self.override.disable)

        self.owner = User.objects.create_user(
            username="audit_owner", email="ao@example.com", password="Str0ngVaultPass!99"
        )
        self.recipient = User.objects.create_user(
            username="audit_rec", email="ar@example.com", password="Str0ngVaultPass!99"
        )
        self.outsider = User.objects.create_user(
            username="audit_out", email="aout@example.com", password="Str0ngVaultPass!99"
        )

    def test_full_lifecycle_records_valid_hash_chain_and_scoped_history(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(
                reverse("accounts:login"),
                {"username": "audit_owner", "password": "Str0ngVaultPass!99"},
            )
            upload = SimpleUploadedFile("audit_doc.txt", b"Hello Audit", content_type="text/plain")
            self.client.post(reverse("documents:upload"), {"file": upload})
            doc = Document.objects.get(owner=self.owner)

            self.client.post(
                reverse("sharing:manage_document", args=[doc.id]),
                {"recipient": "audit_rec", "permission": "DOWNLOAD"},
            )
            perm = DocumentPermission.objects.get(document=doc, user=self.recipient)
            self.client.post(reverse("accounts:logout"))

            # Recipient views & downloads
            self.client.post(
                reverse("accounts:login"),
                {"username": "audit_rec", "password": "Str0ngVaultPass!99"},
            )
            self.client.get(reverse("documents:viewer", args=[doc.id]))
            dl = self.client.get(reverse("documents:download", args=[doc.id]))
            b"".join(dl.streaming_content)
            self.client.post(reverse("accounts:logout"))

            # Owner revokes & deletes
            self.client.post(
                reverse("accounts:login"),
                {"username": "audit_owner", "password": "Str0ngVaultPass!99"},
            )
            self.client.post(reverse("sharing:revoke_permission", args=[doc.id, perm.id]))
            self.client.post(reverse("documents:delete", args=[doc.id]))

        actions = list(AuditLog.objects.order_by("id").values_list("action", flat=True))
        for expected in [
            "USER_LOGIN",
            "DOCUMENT_UPLOAD",
            "DOCUMENT_SHARE",
            "DOCUMENT_VIEW",
            "DOCUMENT_DOWNLOAD",
            "DOCUMENT_REVOKE",
            "DOCUMENT_DELETE",
        ]:
            self.assertIn(expected, actions)

        # Hash chain + anchor verification passes
        res = verify_audit_chain(check_anchor=True)
        self.assertTrue(res.valid)
        self.assertTrue(res.anchor_verified)

        out = StringIO()
        call_command("verify_audit_chain", "--check-anchor", stdout=out)
        self.assertIn("Audit chain verified", out.getvalue())

        # Outsider cannot see owner's document events in Audit History
        outsider_client = self.client_class()
        outsider_client.force_login(self.outsider)
        hist_resp = outsider_client.get(reverse("audit:history"))
        self.assertEqual(hist_resp.status_code, 200)
        self.assertNotContains(hist_resp, "audit_doc.txt")

    def test_sec_08_update_and_delete_blocked_at_orm_and_database_layers(self):
        self.client.force_login(self.owner)
        upload = SimpleUploadedFile("lock.txt", b"Immutable", content_type="text/plain")
        self.client.post(reverse("documents:upload"), {"file": upload})
        entry = AuditLog.objects.first()

        # ORM model instance mutation blocked
        entry.action = "TAMPERED"
        with self.assertRaises(AuditImmutabilityError):
            entry.save()
        with self.assertRaises(AuditImmutabilityError):
            entry.delete()

        # ORM QuerySet bulk update/delete blocked
        with self.assertRaises(AuditImmutabilityError):
            AuditLog.objects.filter(pk=entry.pk).update(action="TAMPERED")
        with self.assertRaises(AuditImmutabilityError):
            AuditLog.objects.filter(pk=entry.pk).delete()

        # Raw SQL mutation blocked by database trigger
        with connection.cursor() as cursor:
            with self.assertRaises(DatabaseError):
                cursor.execute(
                    "UPDATE audit_auditlog SET action = 'TAMPERED' WHERE id = %s",
                    [entry.id],
                )
            with self.assertRaises(DatabaseError):
                cursor.execute(
                    "DELETE FROM audit_auditlog WHERE id = %s",
                    [entry.id],
                )

    def test_sec_09_tamper_in_test_fixture_detected_by_chain_verification(self):
        self.client.force_login(self.owner)
        upload = SimpleUploadedFile("chain.txt", b"Chain test", content_type="text/plain")
        self.client.post(reverse("documents:upload"), {"file": upload})
        self.client.post(reverse("accounts:logout"))

        entry = AuditLog.objects.order_by("id").first()

        # Simulate an attacker with DB superuser power dropping the trigger and altering payload
        with connection.cursor() as cursor:
            if connection.vendor == "sqlite":
                cursor.execute("DROP TRIGGER IF EXISTS trg_prevent_auditlog_update;")
            elif connection.vendor == "postgresql":
                cursor.execute("DROP TRIGGER IF EXISTS trg_prevent_auditlog_mutation ON audit_auditlog;")
            cursor.execute(
                "UPDATE audit_auditlog SET action = 'FORGED_ACTION' WHERE id = %s",
                [entry.id],
            )

        res = verify_audit_chain()
        self.assertFalse(res.valid)
        self.assertEqual(res.broken_at_id, entry.id)

        with self.assertRaises(CommandError):
            call_command("verify_audit_chain")
