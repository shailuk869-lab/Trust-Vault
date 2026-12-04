import tempfile
import uuid
from pathlib import Path
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.documents.models import Document
from apps.sharing.models import DocumentPermission

User = get_user_model()


class ProtectedAccessAndRevocationTests(TestCase):
    """
    Phase 5 tests covering G1, G2, G3 and SEC-01, SEC-03, SEC-04, SEC-05, SEC-06.
    """

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.owner = User.objects.create_user(
            username="owner_p", email="ownerp@example.com", password="Str0ngVaultPass!99"
        )
        self.viewer = User.objects.create_user(
            username="viewer_p", email="viewerp@example.com", password="Str0ngVaultPass!99"
        )
        self.downloader = User.objects.create_user(
            username="downloader_p", email="downloaderp@example.com", password="Str0ngVaultPass!99"
        )
        self.stranger = User.objects.create_user(
            username="stranger_p", email="strangerp@example.com", password="Str0ngVaultPass!99"
        )

        self.storage_override = override_settings(PRIVATE_STORAGE_ROOT=Path(self.temp_dir.name))
        self.storage_override.enable()
        self.addCleanup(self.storage_override.disable)

        self.client.force_login(self.owner)
        pdf_bytes = b"%PDF-1.4\nConfidential TrustVault Content\n%%EOF"
        upload = SimpleUploadedFile("confidential.pdf", pdf_bytes, content_type="application/pdf")
        self.client.post(reverse("documents:upload"), {"file": upload}, follow=True)
        self.client.logout()
        self.doc = Document.objects.get(owner=self.owner)

        self.perm_view = DocumentPermission.objects.create(
            document=self.doc, user=self.viewer, permission="VIEW", granted_by=self.owner
        )
        self.perm_dl = DocumentPermission.objects.create(
            document=self.doc, user=self.downloader, permission="DOWNLOAD", granted_by=self.owner
        )

    def test_sec_01_unauthenticated_requests_denied_no_bytes(self):
        self.client.logout()
        for url_name in ["documents:viewer", "documents:stream_view", "documents:download"]:
            resp = self.client.get(reverse(url_name, args=[self.doc.id]))
            self.assertEqual(resp.status_code, 302)
            self.assertIn(reverse("accounts:login"), resp.url)
            self.assertNotIn(b"Confidential TrustVault Content", resp.content)

    def test_sec_03_id_manipulation_by_unshared_user_denied_without_leaking_filename(self):
        self.client.force_login(self.stranger)
        for url_name in ["documents:detail", "documents:viewer", "documents:stream_view", "documents:download"]:
            resp = self.client.get(reverse(url_name, args=[self.doc.id]))
            self.assertEqual(resp.status_code, 404)
            self.assertNotIn(b"confidential.pdf", resp.content)

        # Random non-existent UUID also returns 404 identically
        random_resp = self.client.get(reverse("documents:stream_view", args=[uuid.uuid4()]))
        self.assertEqual(random_resp.status_code, 404)

    def test_sec_04_view_recipient_can_preview_but_download_endpoint_is_denied(self):
        self.client.force_login(self.viewer)

        viewer_resp = self.client.get(reverse("documents:viewer", args=[self.doc.id]))
        self.assertEqual(viewer_resp.status_code, 200)

        stream_resp = self.client.get(reverse("documents:stream_view", args=[self.doc.id]))
        self.assertEqual(stream_resp.status_code, 200)
        body = b"".join(stream_resp.streaming_content)
        self.assertIn(b"Confidential TrustVault Content", body)
        self.assertEqual(stream_resp["X-Content-Type-Options"], "nosniff")
        self.assertIn("no-store", stream_resp["Cache-Control"])

        # Direct call to download endpoint must be denied (403)
        dl_resp = self.client.get(reverse("documents:download", args=[self.doc.id]))
        self.assertEqual(dl_resp.status_code, 403)

    def test_sec_05_download_recipient_can_view_and_download(self):
        self.client.force_login(self.downloader)

        stream_resp = self.client.get(reverse("documents:stream_view", args=[self.doc.id]))
        self.assertEqual(stream_resp.status_code, 200)
        b"".join(stream_resp.streaming_content)

        dl_resp = self.client.get(reverse("documents:download", args=[self.doc.id]))
        self.assertEqual(dl_resp.status_code, 200)
        self.assertIn("attachment", dl_resp["Content-Disposition"])
        body = b"".join(dl_resp.streaming_content)
        self.assertIn(b"Confidential TrustVault Content", body)

    def test_sec_06_immediate_revocation_invalidates_copied_urls_on_next_request(self):
        copied_viewer_url = reverse("documents:viewer", args=[self.doc.id])
        copied_stream_url = reverse("documents:stream_view", args=[self.doc.id])
        copied_download_url = reverse("documents:download", args=[self.doc.id])

        # Downloader works before revocation
        self.client.force_login(self.downloader)
        r_before = self.client.get(copied_download_url)
        self.assertEqual(r_before.status_code, 200)
        b"".join(r_before.streaming_content)

        # Owner revokes downloader
        self.client.force_login(self.owner)
        revoke_resp = self.client.post(
            reverse("sharing:revoke_permission", args=[self.doc.id, self.perm_dl.id])
        )
        self.assertEqual(revoke_resp.status_code, 302)

        # Next requests by downloader using the exact same copied URLs fail immediately
        self.client.force_login(self.downloader)
        for url in [copied_viewer_url, copied_stream_url, copied_download_url]:
            r_after = self.client.get(url)
            self.assertEqual(r_after.status_code, 404)
