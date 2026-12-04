from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class FrontendPagesTests(TestCase):
    """Phase 7 tests verifying all required Bootstrap pages render cleanly."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="ui_user",
            first_name="UI",
            last_name="Tester",
            email="ui@example.com",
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

    def test_public_auth_pages_render_200(self):
        for route in ["accounts:login", "accounts:register"]:
            resp = self.client.get(reverse(route))
            self.assertEqual(resp.status_code, 200, f"Failed route: {route}")
