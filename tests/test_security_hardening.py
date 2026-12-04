import tempfile
from pathlib import Path
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from apps.documents.models import Document
from apps.documents.storage import LocalPrivateStorage, PrivateStorageError
from apps.sharing.models import DocumentPermission

User = get_user_model()


class SecurityHardeningTests(TestCase):
    """Phase 8 hardening tests: CSRF protection, storage traversal defense, deleted-doc lockout."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.owner = User.objects.create_user(
            username="hard_owner", email="ho@example.com", password="Str0ngVaultPass!99"
        )
        self.recipient = User.objects.create_user(
            username="hard_rec", email="hr@example.com", password="Str0ngVaultPass!99"
        )

    def test_csrf_enforced_on_state_changing_endpoints(self):
        csrf_client = Client(enforce_csrf_checks=True)
        resp = csrf_client.post(
            reverse("accounts:login"),
            {"username": "hard_owner", "password": "Str0ngVaultPass!99"},
        )
        self.assertEqual(resp.status_code, 403)

    def test_local_private_storage_blocks_path_traversal(self):
        storage = LocalPrivateStorage(root=Path(self.temp_dir.name))
        for bad_key in ["../outside.txt", "/etc/passwd", "..\\windows\\system.ini"]:
            with self.assertRaises(PrivateStorageError):
                storage.open_stream(bad_key)

    def test_deleted_document_blocks_all_recipient_access_immediately(self):
        with override_settings(PRIVATE_STORAGE_ROOT=Path(self.temp_dir.name)):
            self.client.force_login(self.owner)
            upload = SimpleUploadedFile("ephemeral.txt", b"Secret text", content_type="text/plain")
            self.client.post(reverse("documents:upload"), {"file": upload})
            doc = Document.objects.get(owner=self.owner)
            DocumentPermission.objects.create(
                document=doc, user=self.recipient, permission="DOWNLOAD", granted_by=self.owner
            )

            # Recipient can access before deletion
            rec_client = Client()
            rec_client.force_login(self.recipient)
            self.assertEqual(rec_client.get(reverse("documents:viewer", args=[doc.id])).status_code, 200)

            # Owner deletes document
            self.client.post(reverse("documents:delete", args=[doc.id]))

            # Recipient is immediately blocked with 404 on every endpoint
            for route in ["documents:detail", "documents:viewer", "documents:stream_view", "documents:download"]:
                self.assertEqual(rec_client.get(reverse(route, args=[doc.id])).status_code, 404)
