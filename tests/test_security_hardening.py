import tempfile
from io import BytesIO
from pathlib import Path
from unittest.mock import MagicMock, patch
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from apps.documents.models import Document
from apps.documents.storage import (
    LocalPrivateStorage,
    PrivateStorageError,
    S3PrivateStorage,
    SupabaseRestPrivateStorage,
)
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

    @override_settings(
        STORAGE_BACKEND="s3",
        AWS_STORAGE_BUCKET_NAME="trustvault-private-bucket",
        AWS_S3_REGION_NAME="us-east-1",
    )
    def test_s3_private_storage_enforces_private_acl_and_streams_without_public_urls(self):
        mock_client = MagicMock()
        mock_client.get_object.return_value = {"Body": BytesIO(b"private-s3-bytes")}
        with patch("boto3.client", return_value=mock_client):
            s3 = S3PrivateStorage()
            s3.save("vault/abc/xyz.bin", BytesIO(b"private-s3-bytes"))
            mock_client.upload_fileobj.assert_called_once()
            _, kwargs = mock_client.upload_fileobj.call_args
            self.assertEqual(kwargs["ExtraArgs"]["ContentType"], "application/octet-stream")
            self.assertNotIn("public-read", str(kwargs["ExtraArgs"]))

            body = s3.open_stream("vault/abc/xyz.bin")
            self.assertEqual(body.read(), b"private-s3-bytes")
            mock_client.generate_presigned_url.assert_not_called()

    def test_png_and_csv_upload_and_viewer_rendering(self):
        with override_settings(PRIVATE_STORAGE_ROOT=Path(self.temp_dir.name)):
            self.client.force_login(self.owner)
            png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
            csv_bytes = b"name,role\nalice,owner\n"

            self.client.post(
                reverse("documents:upload"),
                {"file": SimpleUploadedFile("diagram.png", png_bytes, content_type="image/png")},
            )
            self.client.post(
                reverse("documents:upload"),
                {"file": SimpleUploadedFile("users.csv", csv_bytes, content_type="text/csv")},
            )

            png_doc = Document.objects.get(original_filename="diagram.png")
            csv_doc = Document.objects.get(original_filename="users.csv")

            png_viewer = self.client.get(reverse("documents:viewer", args=[png_doc.id]))
            self.assertEqual(png_viewer.status_code, 200)
            self.assertContains(png_viewer, reverse("documents:stream_view", args=[png_doc.id]))

            csv_viewer = self.client.get(reverse("documents:viewer", args=[csv_doc.id]))
            self.assertEqual(csv_viewer.status_code, 200)
            self.assertContains(csv_viewer, "alice,owner")

    @override_settings(
        ALLOWED_HOSTS=["trustvault.onrender.com"],
        SECURE_SSL_REDIRECT=True,
        SECURE_REDIRECT_EXEMPT=[r"^health/$"],
    )
    def test_health_endpoint_exempt_from_ssl_redirect_for_paas_probes(self):
        # Internal orchestrator probe using pod IP over HTTP must still get 200
        health_resp = self.client.get(reverse("core:health"), HTTP_HOST="10.244.0.15:10000")
        self.assertEqual(health_resp.status_code, 200)

        # Normal endpoints still enforce ALLOWED_HOSTS and HTTPS redirect
        bad_host_resp = self.client.get(reverse("core:dashboard"), HTTP_HOST="10.244.0.15:10000")
        self.assertEqual(bad_host_resp.status_code, 400)

        root_resp = self.client.get(reverse("core:dashboard"), HTTP_HOST="trustvault.onrender.com")
        self.assertEqual(root_resp.status_code, 301)
        self.assertTrue(root_resp["Location"].startswith("https://"))

    @override_settings(
        STORAGE_BACKEND="supabase",
        SUPABASE_URL="https://example.supabase.co",
        SUPABASE_SERVICE_ROLE_KEY="test-service-role-key",
        SUPABASE_STORAGE_BUCKET="trustvault-private",
    )
    def test_supabase_storage_creates_private_bucket_and_streams_bytes(self):
        fake_resp = MagicMock()
        fake_resp.__enter__.return_value = fake_resp
        fake_resp.read.return_value = b"supabase-private-bytes"
        calls = []

        def fake_urlopen(req, timeout=15):
            calls.append((req.full_url, req.get_method(), req.data))
            if req.get_method() == "GET":
                return BytesIO(b"supabase-private-bytes")
            return fake_resp

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            supa = SupabaseRestPrivateStorage()
            supa.save("vault/ab/file.bin", BytesIO(b"supabase-private-bytes"))
            stream = supa.open_stream("vault/ab/file.bin")
            self.assertEqual(stream.read(), b"supabase-private-bytes")
            supa.delete("vault/ab/file.bin")

        # Verify bucket creation explicitly sets public: False
        self.assertIn(b'"public": false', calls[0][2])
