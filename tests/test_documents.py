import tempfile
from pathlib import Path
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.documents.models import Document

User = get_user_model()


class DocumentStorageAndValidationTests(TestCase):
    """Phase 3 tests: private upload, allowlist/content validation, default privacy."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.owner = User.objects.create_user(
            username="owner1", email="owner1@example.com", password="Str0ngVaultPass!99"
        )
        self.other = User.objects.create_user(
            username="other1", email="other1@example.com", password="Str0ngVaultPass!99"
        )

    def test_valid_pdf_upload_stores_under_opaque_key_and_is_private_by_default(self):
        with override_settings(PRIVATE_STORAGE_ROOT=Path(self.temp_dir.name)):
            self.client.force_login(self.owner)
            pdf_bytes = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF"
            upload = SimpleUploadedFile(
                "../../secret_contract.pdf",
                pdf_bytes,
                content_type="application/pdf",
            )
            resp = self.client.post(reverse("documents:upload"), {"file": upload})
            self.assertRedirects(resp, reverse("documents:my_documents"))

            doc = Document.objects.get(owner=self.owner)
            # Filename sanitized (no path traversal)
            self.assertEqual(doc.original_filename, "secret_contract.pdf")
            # Storage key does not contain original filename
            self.assertNotIn("secret_contract", doc.storage_key)
            self.assertTrue((Path(self.temp_dir.name) / doc.storage_key).exists())

            # Owner sees document in My Documents & detail
            list_resp = self.client.get(reverse("documents:my_documents"))
            self.assertContains(list_resp, "secret_contract.pdf")
            self.assertNotContains(list_resp, doc.storage_key)

            # SEC-02: Unshared user cannot inspect detail or delete
            self.client.force_login(self.other)
            other_detail = self.client.get(reverse("documents:detail", args=[doc.id]))
            self.assertEqual(other_detail.status_code, 404)
            other_del = self.client.post(reverse("documents:delete", args=[doc.id]))
            self.assertEqual(other_del.status_code, 404)
            doc.refresh_from_db()
            self.assertTrue(doc.is_active)

            # SEC-12: Storage key is never served as a static URL
            static_probe = self.client.get(f"/static/{doc.storage_key}")
            self.assertEqual(static_probe.status_code, 404)

    def test_sec_10_rejects_disallowed_extension_spoofed_magic_and_oversized(self):
        with override_settings(
            PRIVATE_STORAGE_ROOT=Path(self.temp_dir.name),
            MAX_UPLOAD_SIZE_BYTES=100,
        ):
            self.client.force_login(self.owner)

            # Disallowed executable extension
            exe_file = SimpleUploadedFile("payload.exe", b"MZ\x90\x00", content_type="application/octet-stream")
            resp1 = self.client.post(reverse("documents:upload"), {"file": exe_file})
            self.assertEqual(resp1.status_code, 200)
            self.assertEqual(Document.objects.count(), 0)

            # Spoofed PDF extension containing HTML/JS
            fake_pdf = SimpleUploadedFile("evil.pdf", b"<script>alert(1)</script>", content_type="application/pdf")
            resp2 = self.client.post(reverse("documents:upload"), {"file": fake_pdf})
            self.assertEqual(resp2.status_code, 200)
            self.assertEqual(Document.objects.count(), 0)

            # Oversized valid text file
            big_txt = SimpleUploadedFile("notes.txt", b"A" * 150, content_type="text/plain")
            resp3 = self.client.post(reverse("documents:upload"), {"file": big_txt})
            self.assertEqual(resp3.status_code, 200)
            self.assertEqual(Document.objects.count(), 0)
