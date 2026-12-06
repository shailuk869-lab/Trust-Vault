from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class AccountsSecurityTests(TestCase):
    """Phase 2 tests for registration, authentication, session invalidation, and CSRF."""

    def test_registration_creates_hashed_user_and_enforces_unique_email(self):
        url = reverse("accounts:register")
        payload = {
            "username": "alice",
            "first_name": "Alice",
            "last_name": "Smith",
            "email": "Alice@example.com",
            "password1": "Str0ngVaultPass!99",
            "password2": "Str0ngVaultPass!99",
        }
        response = self.client.post(url, payload)
        self.assertRedirects(response, reverse("accounts:login"))

        alice = User.objects.get(username="alice")
        self.assertEqual(alice.email, "alice@example.com")
        self.assertNotEqual(alice.password, "Str0ngVaultPass!99")
        self.assertTrue(alice.check_password("Str0ngVaultPass!99"))

        # Duplicate email (case-insensitive) must be rejected
        dup_payload = {
            "username": "alice2",
            "first_name": "Alice",
            "last_name": "Two",
            "email": "ALICE@EXAMPLE.COM",
            "password1": "Str0ngVaultPass!99",
            "password2": "Str0ngVaultPass!99",
        }
        dup_response = self.client.post(url, dup_payload)
        self.assertEqual(dup_response.status_code, 200)
        self.assertFalse(User.objects.filter(username="alice2").exists())

    def test_protected_routes_require_authentication(self):
        for route in ["core:dashboard", "accounts:profile"]:
            resp = self.client.get(reverse(route))
            self.assertEqual(resp.status_code, 302)
            self.assertIn(reverse("accounts:login"), resp.url)

        api_resp = self.client.get(reverse("accounts:recipient_lookup_api"))
        self.assertIn(api_resp.status_code, (401, 403))

    def test_sec_11_logout_invalidates_session_and_rejects_reuse(self):
        user = User.objects.create_user(
            username="bob",
            email="bob@example.com",
            password="Str0ngVaultPass!99",
        )
        login_resp = self.client.post(
            reverse("accounts:login"),
            {"username": "bob", "password": "Str0ngVaultPass!99"},
        )
        self.assertRedirects(login_resp, reverse("core:dashboard"))
        old_session_key = self.client.session.session_key
        self.assertIsNotNone(old_session_key)

        # Profile works while authenticated
        self.assertEqual(self.client.get(reverse("accounts:profile")).status_code, 200)

        # GET logout must NOT log out (405 Method Not Allowed)
        get_logout = self.client.get(reverse("accounts:logout"))
        self.assertEqual(get_logout.status_code, 405)
        self.assertEqual(self.client.get(reverse("accounts:profile")).status_code, 200)

        # POST logout invalidates session
        post_logout = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(post_logout, reverse("accounts:login"))

        # Reusing old session cookie is denied
        self.client.cookies["sessionid"] = old_session_key
        after_logout = self.client.get(reverse("accounts:profile"))
        self.assertEqual(after_logout.status_code, 302)
        self.assertIn(reverse("accounts:login"), after_logout.url)

    def test_login_page_prevents_caching_and_redirects_authenticated_user(self):
        login_get = self.client.get(reverse("accounts:login"))
        self.assertEqual(login_get.status_code, 200)
        cache_ctrl = login_get.headers.get("Cache-Control", "")
        self.assertIn("no-store", cache_ctrl)

        user = User.objects.create_user(
            username="backbtn",
            email="backbtn@example.com",
            password="Str0ngVaultPass!99",
        )
        self.client.force_login(user)
        revisit = self.client.get(reverse("accounts:login"))
        self.assertRedirects(revisit, reverse("core:dashboard"))
