"""
Private storage abstraction for TrustVault (Section 7 & Section 11).

- Local development: writes under PRIVATE_STORAGE_ROOT (outside STATIC_ROOT).
- Production: writes to a private S3-compatible bucket via boto3.
Neither backend exposes public URLs or long-lived presigned URLs.
"""

from pathlib import Path
import uuid
from django.conf import settings


class PrivateStorageError(Exception):
    """Raised when private storage operations fail safely."""


def generate_opaque_storage_key() -> str:
    """Generate a collision-free, unguessable storage key without filename metadata."""
    part1 = uuid.uuid4().hex[:8]
    part2 = uuid.uuid4().hex
    return f"vault/{part1}/{part2}.bin"


class LocalPrivateStorage:
    """Private filesystem storage outside static/ and media/ roots."""

    def __init__(self, root: Path | None = None):
        self.root = Path(root or settings.PRIVATE_STORAGE_ROOT).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve_safe_path(self, storage_key: str) -> Path:
        if not storage_key or ".." in storage_key or storage_key.startswith(("/", "\\")):
            raise PrivateStorageError("Invalid storage key.")
        target = (self.root / storage_key).resolve()
        if not target.is_relative_to(self.root):
            raise PrivateStorageError("Path traversal blocked.")
        return target

    def save(self, storage_key: str, file_obj) -> None:
        target = self._resolve_safe_path(storage_key)
        target.parent.mkdir(parents=True, exist_ok=True)
        file_obj.seek(0)
        with open(target, "wb") as dest:
            for chunk in file_obj.chunks() if hasattr(file_obj, "chunks") else iter(lambda: file_obj.read(65536), b""):
                dest.write(chunk)

    def open_stream(self, storage_key: str):
        target = self._resolve_safe_path(storage_key)
        if not target.exists() or not target.is_file():
            raise PrivateStorageError("Stored object not found.")
        return open(target, "rb")

    def delete(self, storage_key: str) -> None:
        target = self._resolve_safe_path(storage_key)
        if target.exists() and target.is_file():
            target.unlink()


class S3PrivateStorage:
    """Private S3-compatible object storage streamed through Django backend."""

    def __init__(self):
        import boto3
        from botocore.config import Config

        self.bucket = settings.AWS_STORAGE_BUCKET_NAME
        if not self.bucket:
            raise PrivateStorageError("AWS_STORAGE_BUCKET_NAME is not configured.")
        client_kwargs = {}
        if getattr(settings, "AWS_S3_REGION_NAME", ""):
            client_kwargs["region_name"] = settings.AWS_S3_REGION_NAME
        if getattr(settings, "AWS_S3_ENDPOINT_URL", ""):
            client_kwargs["endpoint_url"] = settings.AWS_S3_ENDPOINT_URL
            client_kwargs["config"] = Config(s3={"addressing_style": "path"})
        if getattr(settings, "AWS_ACCESS_KEY_ID", "") and getattr(settings, "AWS_SECRET_ACCESS_KEY", ""):
            client_kwargs["aws_access_key_id"] = settings.AWS_ACCESS_KEY_ID
            client_kwargs["aws_secret_access_key"] = settings.AWS_SECRET_ACCESS_KEY
        self.client = boto3.client("s3", **client_kwargs)

    def save(self, storage_key: str, file_obj) -> None:
        from botocore.exceptions import BotoCoreError, ClientError

        file_obj.seek(0)
        extra_args = {"ContentType": "application/octet-stream"}
        object_acl = getattr(settings, "AWS_S3_OBJECT_ACL", "")
        if object_acl:
            extra_args["ACL"] = object_acl
        try:
            self.client.upload_fileobj(
                file_obj,
                self.bucket,
                storage_key,
                ExtraArgs=extra_args,
            )
        except (BotoCoreError, ClientError) as exc:
            raise PrivateStorageError("Failed to upload object to private storage.") from exc

    def open_stream(self, storage_key: str):
        from botocore.exceptions import BotoCoreError, ClientError

        try:
            response = self.client.get_object(Bucket=self.bucket, Key=storage_key)
            return response["Body"]
        except (BotoCoreError, ClientError) as exc:
            raise PrivateStorageError("Stored object unavailable.") from exc

    def delete(self, storage_key: str) -> None:
        from botocore.exceptions import BotoCoreError, ClientError

        try:
            self.client.delete_object(Bucket=self.bucket, Key=storage_key)
        except (BotoCoreError, ClientError) as exc:
            raise PrivateStorageError("Failed to delete object from private storage.") from exc


class SupabaseRestPrivateStorage:
    """
    Private Supabase Storage REST adapter using SUPABASE_URL and
    SUPABASE_SERVICE_ROLE_KEY. Bucket is always created with public=False,
    and bytes are streamed strictly through Django (never public URLs).
    """

    def __init__(self):
        import os

        self.base_url = (
            getattr(settings, "SUPABASE_URL", "") or os.getenv("SUPABASE_URL", "")
        ).rstrip("/")
        self.service_key = (
            getattr(settings, "SUPABASE_SERVICE_ROLE_KEY", "")
            or os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
        ).strip()
        self.bucket = (
            getattr(settings, "SUPABASE_STORAGE_BUCKET", "")
            or os.getenv("SUPABASE_STORAGE_BUCKET", "trustvault-private")
        ).strip()
        if not self.base_url or not self.service_key:
            raise PrivateStorageError("Supabase Storage credentials are not configured.")

    def _headers(self, content_type: str | None = None) -> dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self.service_key}",
            "apikey": self.service_key,
        }
        if content_type:
            headers["Content-Type"] = content_type
        return headers

    def _ensure_private_bucket(self) -> None:
        import json
        import urllib.error
        import urllib.request

        req = urllib.request.Request(
            f"{self.base_url}/storage/v1/bucket",
            data=json.dumps({"id": self.bucket, "name": self.bucket, "public": False}).encode("utf-8"),
            headers=self._headers("application/json"),
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15):
                return
        except urllib.error.HTTPError as exc:
            # 409 Conflict / 400 Duplicate means bucket already exists
            if exc.code in {400, 409}:
                return
            raise PrivateStorageError("Failed to initialize private Supabase bucket.") from exc
        except urllib.error.URLError as exc:
            raise PrivateStorageError("Unable to reach Supabase Storage.") from exc

    def save(self, storage_key: str, file_obj) -> None:
        import urllib.error
        import urllib.request

        self._ensure_private_bucket()
        file_obj.seek(0)
        payload = file_obj.read()
        req = urllib.request.Request(
            f"{self.base_url}/storage/v1/object/{self.bucket}/{storage_key}",
            data=payload,
            headers={**self._headers("application/octet-stream"), "x-upsert": "false"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=30):
                return
        except (urllib.error.HTTPError, urllib.error.URLError) as exc:
            raise PrivateStorageError("Failed to upload object to private Supabase storage.") from exc

    def open_stream(self, storage_key: str):
        import urllib.error
        import urllib.request

        req = urllib.request.Request(
            f"{self.base_url}/storage/v1/object/{self.bucket}/{storage_key}",
            headers=self._headers(),
            method="GET",
        )
        try:
            return urllib.request.urlopen(req, timeout=30)
        except (urllib.error.HTTPError, urllib.error.URLError) as exc:
            raise PrivateStorageError("Stored object unavailable in Supabase storage.") from exc

    def delete(self, storage_key: str) -> None:
        import json
        import urllib.error
        import urllib.request

        req = urllib.request.Request(
            f"{self.base_url}/storage/v1/object/{self.bucket}",
            data=json.dumps({"prefixes": [storage_key]}).encode("utf-8"),
            headers=self._headers("application/json"),
            method="DELETE",
        )
        try:
            with urllib.request.urlopen(req, timeout=15):
                return
        except (urllib.error.HTTPError, urllib.error.URLError) as exc:
            raise PrivateStorageError("Failed to delete object from private Supabase storage.") from exc


def get_private_storage():
    """Return the configured private storage backend."""
    backend = getattr(settings, "STORAGE_BACKEND", "local").lower()
    if backend == "s3":
        return S3PrivateStorage()
    if backend == "supabase":
        return SupabaseRestPrivateStorage()
    return LocalPrivateStorage()
