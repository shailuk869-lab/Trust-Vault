# TrustVault — Secure Document Sharing & Access-Control System

TrustVault is a security-focused web application built with **Python**, **Django**, **Django REST Framework**, **Bootstrap 5**, and **PostgreSQL**. Authenticated users can upload confidential documents to private storage, share them with specific registered users using `VIEW` or `DOWNLOAD` permissions, revoke access immediately, and inspect an append-only, tamper-evident audit trail.

---

## Core Security Architecture

- **Private by Default:** Uploaded documents are accessible only to their owner unless explicitly shared.
- **No Public or Presigned File URLs:** Files are stored under opaque UUID keys (`vault/<prefix>/<uuid>.bin`) outside `STATIC_ROOT` (`private_storage/` locally, private S3 bucket in production). Every view/download streams through Django after session authentication, authorization, and audit logging.
- **Deny-by-Default Central Gatekeeper:** `apps/core/permissions.py` enforces ownership, active share grants, and `VIEW` vs `DOWNLOAD` vs owner-only (`SHARE`, `CHANGE_PERMISSION`, `REVOKE`, `DELETE`) rules on every request.
- **Immediate Revocation:** Removing a `DocumentPermission` row takes effect immediately on the very next request—even if a recipient copied the application `/documents/<uuid>/view/` or `/documents/<uuid>/download/` URL.
- **Tamper-Evident Audit Trail:** `apps/audit/services.py` writes canonical JSON payloads linked with a SHA-256 hash chain (`previous_hash` + `event_hash`), protected by ORM immutability guards, read-only Django Admin, database `BEFORE UPDATE OR DELETE` triggers (`apps/audit/migrations/0002_audit_immutability_trigger.py`), and external hash anchoring.

---

## Supported Preview & Upload Formats

- **Allowed extensions:** `.pdf`, `.png`, `.jpg`, `.jpeg`, `.txt`, `.csv`
- **Maximum upload size:** 10 MB (`MAX_UPLOAD_SIZE_BYTES`, configurable)
- **Validation:** Extension allowlist, size > 0 and <= max, magic-byte / UTF-8 signature verification, sanitized display filename, SHA-256 checksum, and path-traversal prevention.
- **Supported viewer previews:** PDF (inline iframe), PNG/JPEG images, and UTF-8 TXT/CSV text preview.

---

## Prerequisites

- Python 3.12+ (developed and verified on Python 3.13.9)
- PostgreSQL 15+ (local installation or Docker)
- Git

---

## Local Setup (PostgreSQL)

1. **Create and activate a virtual environment:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. **Create the PostgreSQL database and user:**
   ```sql
   CREATE USER trustvault_user WITH PASSWORD 'choose-a-strong-password';
   CREATE DATABASE trustvault OWNER trustvault_user;
   ALTER USER trustvault_user CREATEDB; -- needed only if running Django's test runner against PostgreSQL
   ```

3. **Configure environment variables:**
   Copy `.env.example` to `.env` and fill in your `DJANGO_SECRET_KEY` and `DB_PASSWORD` (never commit `.env` to Git):
   ```powershell
   Copy-Item .env.example .env
   ```

4. **Run database migrations:**
   ```powershell
   python manage.py migrate
   ```

5. **Run the development server:**
   ```powershell
   python manage.py runserver
   ```
   Open `http://127.0.0.1:8000/`.

---

## Running Automated Tests & Audit Verification

- **Run tests against PostgreSQL (requires running PostgreSQL + `CREATEDB`):**
  ```powershell
  python manage.py test -v 2
  ```
- **Run offline tests using in-memory SQLite test settings (includes DB trigger enforcement):**
  ```powershell
  python manage.py test --settings=config.settings.test_sqlite -v 2
  ```
- **Verify the audit hash chain:**
  ```powershell
  python manage.py verify_audit_chain --check-anchor
  ```
- **Check production deployment readiness:**
  ```powershell
  python manage.py check --deploy --settings=config.settings.prod
  ```

---

## Cloud Deployment (Docker / Managed PaaS)

TrustVault includes `Dockerfile`, `docker-compose.yml`, and `Procfile` for reproducible cloud hosting:

1. Set `DJANGO_ENV=prod`, a strong `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, and `DATABASE_URL` (PostgreSQL).
2. For private cloud object storage, set:
   ```env
   STORAGE_BACKEND=s3
   AWS_STORAGE_BUCKET_NAME=your-private-bucket
   AWS_S3_REGION_NAME=your-region
   AWS_ACCESS_KEY_ID=...
   AWS_SECRET_ACCESS_KEY=...
   ```
   Ensure the S3 bucket blocks all public access; TrustVault streams objects privately through Django.
3. Run with Docker Compose:
   ```bash
   docker compose up --build -d
   ```

### Backup & Restore Process

- **Database backup:** `pg_dump -Fc -U trustvault_user trustvault > trustvault_backup.dump`
- **Database restore:** `pg_restore -U trustvault_user -d trustvault --clean trustvault_backup.dump`
- **Private storage backup:** Snapshot the private S3 bucket (with bucket versioning enabled) or back up `private_storage/` alongside the database dump so document rows and stored blobs remain synchronized.
