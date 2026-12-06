"""
WSGI config for TrustVault project.
"""

import logging
import os
from django.core.wsgi import get_wsgi_application

env = os.getenv("DJANGO_ENV", "local")
default_settings = "config.settings.prod" if env == "prod" else "config.settings.local"
os.environ.setdefault("DJANGO_SETTINGS_MODULE", default_settings)

application = get_wsgi_application()
logger = logging.getLogger(__name__)


def _ensure_vercel_migrations() -> None:
    """
    On Vercel serverless cold starts, ensure Django migrations are applied once
    using a PostgreSQL advisory lock (fast no-op once tables exist).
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
                recorder = MigrationRecorder(connection)
                required = {
                    ("auth", "0012_alter_user_first_name_max_length"),
                    ("documents", "0001_initial"),
                    ("sharing", "0001_initial"),
                    ("audit", "0002_audit_immutability_trigger"),
                }
                if not recorder.has_table():
                    needs_migrate = True
                else:
                    applied = set(recorder.Migration.objects.values_list("app", "name"))
                    needs_migrate = not required.issubset(applied)
                if needs_migrate:
                    call_command("migrate", interactive=False, verbosity=1)
            finally:
                cursor.execute("SELECT pg_advisory_unlock(77665544);")
    except Exception:
        logger.exception("Vercel auto-migration failed.")
        raise


_ensure_vercel_migrations()
app = application
