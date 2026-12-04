"""
Local development settings for TrustVault.
"""

from .base import *  # noqa: F401, F403
import os

DEBUG = env_bool("DJANGO_DEBUG", True)

if not SECRET_KEY:
    raise RuntimeError(
        "DJANGO_SECRET_KEY must be set in your .env file even for local development."
    )

CSRF_TRUSTED_ORIGINS = [
    o.strip()
    for o in os.getenv("CSRF_TRUSTED_ORIGINS", "http://127.0.0.1:8000,http://localhost:8000").split(",")
    if o.strip()
]

# In local dev over HTTP, secure cookies are False unless explicitly enabled
SESSION_COOKIE_SECURE = env_bool("SESSION_COOKIE_SECURE", False)
CSRF_COOKIE_SECURE = env_bool("CSRF_COOKIE_SECURE", False)
SECURE_SSL_REDIRECT = False
