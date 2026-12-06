"""
Production settings for TrustVault (Cloud deployment).
Enforces HTTPS, secure cookies, strict secret validation, and private S3 storage.
"""

from .base import *  # noqa: F401, F403
import os

DEBUG = False

if not SECRET_KEY or SECRET_KEY.startswith("replace-with"):
    raise RuntimeError("A strong DJANGO_SECRET_KEY must be set in production.")

render_host = os.getenv("RENDER_EXTERNAL_HOSTNAME", "").strip()
if render_host and render_host not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(render_host)

vercel_hosts = [
    os.getenv("VERCEL_URL", "").strip(),
    os.getenv("VERCEL_BRANCH_URL", "").strip(),
    os.getenv("VERCEL_PROJECT_PRODUCTION_URL", "").strip(),
]
for v_host in vercel_hosts:
    if v_host and v_host not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(v_host)

if not ALLOWED_HOSTS:
    raise RuntimeError("DJANGO_ALLOWED_HOSTS must be configured in production.")

# Enforce HTTPS & secure cookies in production (FR-13, Section 10).
# Uses PROD_* overrides so local .env dev flags never weaken production security.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env_bool("PROD_SECURE_SSL_REDIRECT", True)
SECURE_REDIRECT_EXEMPT = [r"^health/$"]
SESSION_COOKIE_SECURE = env_bool("PROD_SESSION_COOKIE_SECURE", True)
CSRF_COOKIE_SECURE = env_bool("PROD_CSRF_COOKIE_SECURE", True)
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True

# SAMEORIGIN is required so the in-app PDF viewer iframe can render same-origin streams.
X_FRAME_OPTIONS = "SAMEORIGIN"
SILENCED_SYSTEM_CHECKS = ["security.W019"]

CSRF_TRUSTED_ORIGINS = [
    o.strip()
    for o in os.getenv("CSRF_TRUSTED_ORIGINS", "").split(",")
    if o.strip()
]
if render_host:
    render_origin = f"https://{render_host}"
    if render_origin not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(render_origin)

for v_host in vercel_hosts:
    if v_host:
        v_origin = f"https://{v_host}"
        if v_origin not in CSRF_TRUSTED_ORIGINS:
            CSRF_TRUSTED_ORIGINS.append(v_origin)

if os.getenv("VERCEL"):
    # Vercel @vercel/python does not execute collectstatic by default; allow WhiteNoise finders.
    WHITENOISE_USE_FINDERS = True
    STATIC_ROOT = Path("/tmp/staticfiles")
    STATIC_ROOT.mkdir(parents=True, exist_ok=True)
    STORAGES = {
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }
    AUDIT_ANCHOR_FILE = Path("/tmp/audit_anchor.json")
    if STORAGE_BACKEND == "local" and os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_SERVICE_ROLE_KEY"):
        STORAGE_BACKEND = "supabase"

# Private S3-compatible object storage settings (used by storage backend in apps/documents)
AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID", "")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "")
AWS_STORAGE_BUCKET_NAME = os.getenv("AWS_STORAGE_BUCKET_NAME", "")
AWS_S3_REGION_NAME = os.getenv("AWS_S3_REGION_NAME", "")
AWS_S3_ENDPOINT_URL = os.getenv("AWS_S3_ENDPOINT_URL", "")
