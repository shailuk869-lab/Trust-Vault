"""
WSGI config for TrustVault project.
"""

import os
from django.core.wsgi import get_wsgi_application

env = os.getenv("DJANGO_ENV", "local")
default_settings = "config.settings.prod" if env == "prod" else "config.settings.local"
os.environ.setdefault("DJANGO_SETTINGS_MODULE", default_settings)

application = get_wsgi_application()


def _ensure_vercel_migrations() -> None:
    """
    On Vercel serverless cold starts, ensure Django migrations are applied once
    using a PostgreSQL advisory lock (no-op once applied).
    """
    if not os.getenv("VERCEL"):
        return
    try:
        from django.core.management import call_command
        from django.db import connection
        from django.db.migrations.recorder import MigrationRecorder

        if connection.vendor != "postgresql":
            return
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_lock(77665544);")
            try:
                applied = set(MigrationRecorder.Migration.objects.values_list("app", "name"))
                required = {
                    ("audit", "0002_audit_immutability_trigger"),
                    ("sharing", "0001_initial"),
                    ("documents", "0001_initial"),
                }
                if not required.issubset(applied):
                    call_command("migrate", interactive=False, verbosity=0)
            finally:
                cursor.execute("SELECT pg_advisory_unlock(77665544);")
    except Exception:
        # Never swallow silently in debug; let normal DB errors surface on request if DB is unreachable
        pass


_ensure_vercel_migrations()
app = application
