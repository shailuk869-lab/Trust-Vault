from pathlib import Path
import tempfile
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.documents.models import Document
from apps.sharing.models import DocumentPermission

User = get_user_model()


class FrontendPagesTests(TestCase):
    """Phase 7+ tests verifying all required Bootstrap pages and UI elements render cleanly."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="ui_user",
            first_name="UI",
            last_name="Tester",
            email="ui@example.com",
            password="Str0ngVaultPass!99",
        )
        self.other = User.objects.create_user(
            username="ui_other",
            first_name="Other",
            last_name="User",
            email="uiother@example.com",
            password="Str0ngVaultPass!99",
        )

    def test_all_primary_authenticated_pages_render_200(self):
        self.client.force_login(self.user)
        routes = [
            "core:dashboard",
            "documents:my_documents",
            "documents:upload",
            "sharing:shared_with_me",
            "sharing:overview",
            "audit:history",
            "accounts:profile",
        ]
        for route in routes:
            resp = self.client.get(reverse(route))
            self.assertEqual(resp.status_code, 200, f"Failed route: {route}")

        dash = self.client.get(reverse("core:dashboard"))
        for expected_text in [
            "Send",
            "Receive",
            "History",
            "Bluetooth Quick Share",
            "vaultOverviewChart",
            "auditIntegrityChart",
            "sendShareModal",
        ]:
            self.assertContains(dash, expected_text)

    def test_public_auth_pages_render_200(self):
        login_resp = self.client.get(reverse("accounts:login"))
        self.assertEqual(login_resp.status_code, 200)
        self.assertNotContains(login_resp, "tv-login-quote")
        reg_resp = self.client.get(reverse("accounts:register"))
        self.assertEqual(reg_resp.status_code, 200)

    def test_my_documents_and_shared_with_me_show_metadata_and_permitted_actions(self):
        with tempfile.TemporaryDirectory() as tmpdir, override_settings(PRIVATE_STORAGE_ROOT=Path(tmpdir)):
            self.client.force_login(self.user)
            upload = SimpleUploadedFile("brief.txt", b"Hello TrustVault", content_type="text/plain")
            self.client.post(reverse("documents:upload"), {"file": upload})
            doc = Document.objects.get(owner=self.user)

            my_docs = self.client.get(reverse("documents:my_documents"))
            for expected in ["Owner:", "Permission:", "Actions:", "View", "Download", "Share", "Bluetooth Quick Share"]:
                self.assertContains(my_docs, expected)

            DocumentPermission.objects.create(
                document=doc, user=self.other, permission="VIEW", granted_by=self.user
            )
            rec_client = self.client_class()
            rec_client.force_login(self.other)
            shared = rec_client.get(reverse("sharing:shared_with_me"))
            for expected in ["Owner:", "Permission:", "Shared On:", "VIEW ONLY", "View"]:
                self.assertContains(shared, expected)
            # VIEW-only user must not be offered a download/Bluetooth file button
            self.assertNotContains(shared, reverse("documents:download", args=[doc.id]))
