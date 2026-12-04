from django.conf import settings
from django.test import SimpleTestCase
from django.urls import reverse


class FoundationTests(SimpleTestCase):
    """Phase 1 smoke checks verifying settings isolation and basic routing."""

    def test_health_endpoint_returns_ok(self):
        response = self.client.get(reverse("core:health"))
        self.assertEqual(response.status_code, 200)
        self.assertJSONEqual(
            response.content,
            {"status": "ok", "service": "trustvault"},
        )

    def test_private_storage_is_outside_static_root(self):
        static_root = settings.STATIC_ROOT.resolve()
        private_root = settings.PRIVATE_STORAGE_ROOT.resolve()
        self.assertFalse(private_root.is_relative_to(static_root))
        self.assertNotIn(private_root, [p.resolve() for p in settings.STATICFILES_DIRS])
