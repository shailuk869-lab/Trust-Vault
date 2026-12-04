# TrustVault Threat Model & Security Verification (`THREATS.md`)

This document maps threats to TrustVault's five mandatory security guarantees (**G1–G5**), upload/storage/session protections, architectural mitigations, and automated regression tests (`SEC-01` through `SEC-12`).

---

## Security Guarantees Matrix

| Guarantee | Threat & Impact | Mitigation Implemented | Automated Verification |
| :--- | :--- | :--- | :--- |
| **G1 – No Unauthorized Access** | Unauthenticated users or unshared User B attempt IDOR / UUID guessing or direct API calls to read User A's private documents. | `@login_required` + DRF `IsAuthenticated` default; centralized `authorize_document_action()` in `apps/core/permissions.py` denies by default and returns `404` for unshared users without leaking document names or existence (`FR-14`). | `SEC-01`, `SEC-02`, `SEC-03` in `tests/test_protected_access.py` & `tests/test_documents.py` |
| **G2 – Immediate Revocation** | Recipient saves `/documents/<uuid>/viewer/`, `/view/`, or `/download/` URL and attempts reuse after owner revokes access (or after browser cache). | No public URLs or long-lived presigned URLs are issued. Every request streams via Django after live `DocumentPermission` lookup, setting `Cache-Control: no-store, no-cache, must-revalidate, private`. | `SEC-06` in `tests/test_protected_access.py`, `test_deleted_document_blocks_all_recipient_access_immediately` in `tests/test_security_hardening.py` |
| **G3 – Permission Enforcement** | Recipient granted `VIEW` attempts direct call to `/documents/<uuid>/download/` (bypassing hidden UI buttons). | `download_document_view` enforces `authorize_document_action(..., DocumentAction.DOWNLOAD)`, returning HTTP `403` and logging `ACCESS_DENIED` if role is `VIEW`. | `SEC-04`, `SEC-05` in `tests/test_protected_access.py` |
| **G4 – Owner-Only Control** | Recipient (even with `DOWNLOAD`) or unshared user posts to share, change permission, revoke, or delete endpoints. | `SHARE`, `CHANGE_PERMISSION`, `REVOKE`, and `DELETE` require `role == "OWNER"` inside `authorize_document_action`. Non-owners are rejected with `403`/`404` and zero state change. | `SEC-07` in `tests/test_sharing.py` |
| **G5 – Tamper-Evident Audit** | Malicious user or compromised app path modifies or deletes historical `AuditLog` entries to hide activity. | 1. Model `save()`/`delete()` & QuerySet `.update()`/`.delete()` raise `AuditImmutabilityError`.<br>2. Django Admin disables add/change/delete.<br>3. DB migration `0002_audit_immutability_trigger.py` installs `BEFORE UPDATE OR DELETE` triggers.<br>4. SHA-256 hash chain (`previous_hash \| canonical_payload`) + external anchor (`AUDIT_ANCHOR_FILE`) + `verify_audit_chain` command. | `SEC-08`, `SEC-09` in `tests/test_audit.py` |

---

## Additional Threat Mitigations

| Threat | Impact | Mitigation | Verification |
| :--- | :--- | :--- | :--- |
| **Malicious / Spoofed Uploads** | Stored XSS, oversized DoS, or executable payload disguised as PDF/image. | Explicit extension allowlist (`.pdf`, `.png`, `.jpg`, `.jpeg`, `.txt`, `.csv`), max size limit, magic-byte & UTF-8 content validation, sanitized filename metadata only, opaque UUID storage key, `X-Content-Type-Options: nosniff`. | `SEC-10` in `tests/test_documents.py` |
| **Direct Public Storage Access / Path Traversal** | Bypassing Django authorization by hitting `/static/...` or traversing `../` storage keys. | `PRIVATE_STORAGE_ROOT` is outside `STATIC_ROOT`; `LocalPrivateStorage._resolve_safe_path()` enforces `.is_relative_to(root)`; S3 backend enforces `ACL="private"` and streams via Django. | `SEC-12` in `tests/test_documents.py`, `test_foundation.py`, `test_local_private_storage_blocks_path_traversal` in `tests/test_security_hardening.py` |
| **Session Reuse / CSRF / Message Leakage** | Reusing old session cookie after logout; cross-site forged POSTs; flash messages leaking across sessions. | POST-only CSRF-protected logout (`auth_logout` flushes session), `SESSION_COOKIE_HTTPONLY=True`, `SessionStorage` for flash messages, `SECURE_*` cookies & HSTS in `prod.py`. | `SEC-11` in `tests/test_accounts.py`, `test_csrf_enforced_on_state_changing_endpoints` in `tests/test_security_hardening.py` |
| **Secret Exposure** | Database credentials or `DJANGO_SECRET_KEY` committed to Git. | `.gitignore` excludes `.env`, `private_storage/`, `.venv/`; `.env.example` contains safe placeholders only; `prod.py` fails fast if placeholder secret is used. | Verified via `git status` and `manage.py check --deploy` |

---

## Known Limitations (PRD Section 1.2)

- Revocation prevents all future requests to TrustVault but cannot remotely erase files already downloaded before revocation.
- `VIEW` mode blocks the server download endpoint but cannot prevent OS screenshots, camera photos, or manual transcription.
- A hash chain detects tampering in historical records; for environments where an attacker controls both the database superuser and the host filesystem, the external anchor (`AUDIT_ANCHOR_FILE`) should be shipped to an append-only external sink (e.g., WORM bucket or syslog/SIEM).
