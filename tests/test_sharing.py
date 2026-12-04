from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from pathlib import Path
import tempfile

from apps.documents.models import Document
from apps.sharing.models import DocumentPermission

User = get_user_model()


class SharingAndOwnerControlTests(TestCase):
    """Phase 4 tests: recipient sharing, permission updates, revocation, and G4 owner-only controls."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.owner = User.objects.create_user(
            username="owner_s", email="owners@example.com", password="Str0ngVaultPass!99"
        )
        self.recipient = User.objects.create_user(
            username="rec_s", email="recs@example.com", password="Str0ngVaultPass!99"
        )
        self.outsider = User.objects.create_user(
            username="outsider_s", email="outsiders@example.com", password="Str0ngVaultPass!99"
        )

        with override_settings(PRIVATE_STORAGE_ROOT=Path(self.temp_dir.name)):
            self.client.force_login(self.owner)
            upload = SimpleUploadedFile("report.txt", b"Quarterly report", content_type="text/plain")
            self.client.post(reverse("documents:upload"), {"file": upload})
            self.doc = Document.objects.get(owner=self.owner)

    def test_owner_can_share_update_and_revoke(self):
        self.client.force_login(self.owner)
        share_url = reverse("sharing:manage_document", args=[self.doc.id])

        # Share with VIEW
        resp = self.client.post(share_url, {"recipient": "rec_s", "permission": "VIEW"})
        self.assertRedirects(resp, share_url)
        perm = DocumentPermission.objects.get(document=self.doc, user=self.recipient)
        self.assertEqual(perm.permission, "VIEW")

        # Recipient sees it in Shared With Me
        self.client.force_login(self.recipient)
        shared_page = self.client.get(reverse("sharing:shared_with_me"))
        self.assertContains(shared_page, "report.txt")
        self.assertContains(shared_page, "VIEW ONLY")

        # Owner updates to DOWNLOAD
        self.client.force_login(self.owner)
        upd_url = reverse("sharing:update_permission", args=[self.doc.id, perm.id])
        self.client.post(upd_url, {"permission": "DOWNLOAD"})
        perm.refresh_from_db()
        self.assertEqual(perm.permission, "DOWNLOAD")

        # Owner revokes access
        rev_url = reverse("sharing:revoke_permission", args=[self.doc.id, perm.id])
        self.client.post(rev_url)
        self.assertFalse(DocumentPermission.objects.filter(pk=perm.id).exists())

        # Recipient no longer sees it in Shared With Me
        self.client.force_login(self.recipient)
        shared_after = self.client.get(reverse("sharing:shared_with_me"))
        self.assertNotContains(shared_after, "report.txt")

    def test_sec_07_non_owner_cannot_share_change_revoke_or_delete(self):
        # Grant recipient DOWNLOAD permission
        perm = DocumentPermission.objects.create(
            document=self.doc,
            user=self.recipient,
            permission="DOWNLOAD",
            granted_by=self.owner,
        )

        # Recipient (even with DOWNLOAD) must get 403 on owner-only actions
        self.client.force_login(self.recipient)
        self.assertEqual(
            self.client.post(
                reverse("sharing:manage_document", args=[self.doc.id]),
                {"recipient": "outsider_s", "permission": "VIEW"},
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                reverse("sharing:update_permission", args=[self.doc.id, perm.id]),
                {"permission": "VIEW"},
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                reverse("sharing:revoke_permission", args=[self.doc.id, perm.id])
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(reverse("documents:delete", args=[self.doc.id])).status_code,
            403,
        )

        # Unshared outsider gets 404 (no existence leak)
        self.client.force_login(self.outsider)
        self.assertEqual(
            self.client.post(
                reverse("sharing:manage_document", args=[self.doc.id]),
                {"recipient": "outsider_s", "permission": "VIEW"},
            ).status_code,
            404,
        )

        # State unchanged
        self.assertEqual(DocumentPermission.objects.filter(document=self.doc).count(), 1)
        self.doc.refresh_from_db()
        self.assertTrue(self.doc.is_active)
