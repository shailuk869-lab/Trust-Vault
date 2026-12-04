"""
Upload validation & content inspection safeguards (FR-03, Section 11, SEC-10).
"""

import hashlib
import os
import re
from django.conf import settings
from django.core.exceptions import ValidationError

CANONICAL_MIME_BY_EXTENSION = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".txt": "text/plain",
    ".csv": "text/csv",
}

MAGIC_SIGNATURES = {
    ".pdf": (b"%PDF-",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
}

SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._ -]+")


def sanitize_original_filename(raw_name: str) -> str:
    """Strip directory components and unsafe characters; keep human-readable metadata."""
    base = os.path.basename((raw_name or "").replace("\\", "/")).strip()
    cleaned = SAFE_FILENAME_RE.sub("_", base).strip(". ")
    if not cleaned:
        raise ValidationError("Invalid filename.")
    return cleaned[:255]


def validate_uploaded_file(uploaded_file) -> tuple[str, str, int, str]:
    """
    Validate file size, allowlisted extension, and binary/text content signature.
    Returns (sanitized_filename, canonical_content_type, size_bytes, sha256_hex).
    """
    if uploaded_file is None:
        raise ValidationError("Please select a file to upload.")

    size = getattr(uploaded_file, "size", 0) or 0
    max_size = getattr(settings, "MAX_UPLOAD_SIZE_BYTES", 10 * 1024 * 1024)
    if size <= 0:
        raise ValidationError("Empty files cannot be uploaded.")
    if size > max_size:
        max_mb = max_size / (1024 * 1024)
        raise ValidationError(f"File exceeds the maximum allowed size of {max_mb:.1f} MB.")

    safe_name = sanitize_original_filename(uploaded_file.name)
    _, ext = os.path.splitext(safe_name.lower())
    allowed_exts = set(getattr(settings, "ALLOWED_UPLOAD_EXTENSIONS", CANONICAL_MIME_BY_EXTENSION.keys()))
    if ext not in allowed_exts or ext not in CANONICAL_MIME_BY_EXTENSION:
        raise ValidationError(
            "Unsupported file type. Allowed formats: PDF, PNG, JPG, JPEG, TXT, CSV."
        )

    # Read header sample and compute SHA-256 across chunks without loading huge files at once
    uploaded_file.seek(0)
    header = uploaded_file.read(4096)
    if not header:
        raise ValidationError("Uploaded file appears empty or unreadable.")

    if ext in MAGIC_SIGNATURES:
        if not any(header.startswith(sig) for sig in MAGIC_SIGNATURES[ext]):
            raise ValidationError(
                f"File contents do not match the {ext.upper()} format."
            )
    elif ext in {".txt", ".csv"}:
        if b"\x00" in header:
            raise ValidationError("Binary content is not permitted in text/CSV uploads.")
        try:
            header.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValidationError("Text/CSV files must be valid UTF-8 encoded.") from exc

    uploaded_file.seek(0)
    hasher = hashlib.sha256()
    for chunk in uploaded_file.chunks():
        hasher.update(chunk)
    uploaded_file.seek(0)

    return safe_name, CANONICAL_MIME_BY_EXTENSION[ext], size, hasher.hexdigest()
