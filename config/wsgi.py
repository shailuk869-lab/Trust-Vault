"""
WSGI config for TrustVault project.
"""

import os
from django.core.wsgi import get_wsgi_application

env = os.getenv("DJANGO_ENV", "local")
default_settings = "config.settings.prod" if env == "prod" else "config.settings.local"
os.environ.setdefault("DJANGO_SETTINGS_MODULE", default_settings)

application = get_wsgi_application()
app = application
