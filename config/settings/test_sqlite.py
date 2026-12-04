"""
Test settings using SQLite for offline verification when a local PostgreSQL
daemon is not yet running. Local and production environments remain PostgreSQL.
"""

from .base import *  # noqa: F401, F403

SECRET_KEY = "test-only-ephemeral-secret-key-not-for-production"
DEBUG = False

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

# Use simple static storage during tests so collectstatic is unnecessary.
STORAGES = {
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}

# Fast password hashing during automated tests only.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]
