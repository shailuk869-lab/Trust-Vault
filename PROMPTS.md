# Engineering Prompts, Error Resolutions & Architecture Log (`PROMPTS.md`)

This document records the chronological engineering prompts, dates, architectural decisions, and production errors resolved while building **TrustVault**.

---

## 1. Chronological Engineering Prompts (With Dates)

### 1. `2026-12-04 11:03 IST` — PRD Analysis & Modular System Architecture
**Prompt Summary:**
> Inspect the local Python/PostgreSQL/Git environment, analyze the TrustVault PRD v1.0, and design a phased Django architecture featuring deny-by-default server authorization, private opaque-key file storage, strict `VIEW` vs `DOWNLOAD` enforcement, immediate revocation, and a tamper-evident audit log.
- **Result:** Established split settings (`config/settings/base.py`, `local.py`, `prod.py`), modular Django apps (`accounts`, `documents`, `sharing`, `audit`, `core`), private storage isolation outside `STATIC_ROOT`, and the 9-phase delivery plan.

### 2. `2026-12-04 11:49 IST` — Core Backend, Security Guarantees & Automated Test Suite
**Prompt Summary:**
> Implement all TrustVault backend modules sequentially (`accounts`, `documents`, `sharing`, `audit`), enforce centralized backend authorization (`apps/core/permissions.py`), add database-level `AuditLog` immutability triggers (`BEFORE UPDATE OR DELETE`), and write automated regression tests covering security guarantees `G1–G5` (`SEC-01` through `SEC-12`).
- **Result:** Built all models, migrations, streaming endpoints (`/view/` and `/download/`), SHA-256 hash-chain verification (`verify_audit_chain`), and automated tests verifying access denial (`403`/`404`), immediate revocation, upload magic-byte validation, and tamper detection.

### 3. `2026-12-05 21:34 – 23:04 IST` — Production Health-Check, Host Header & Audit Concurrency Fixes
**Prompt Summary:**
> Diagnose and resolve cloud deployment and database errors: (1) deployment stalling on `/health/` probes (`301` SSL redirect and internal `DisallowedHost`), (2) `S3PrivateStorage` compatibility with ACL-disabled buckets and path-style endpoints, and (3) PostgreSQL `READ COMMITTED` hash-chain race conditions across concurrent workers.
- **Errors Encountered & Fixed:**
  - `DisallowedHost` & `301` redirect during internal HTTP health probes → Added `HealthCheckMiddleware` before `SecurityMiddleware`/`CommonMiddleware` and `SECURE_REDIRECT_EXEMPT = [r"^health/$"]`.
  - `AccessControlListNotSupported` risk on ACL-disabled S3/R2 buckets → Removed mandatory `ACL="private"` header unless explicitly configured and enabled path-style addressing for custom S3 endpoints.
  - Concurrent `AuditLog` writes reading stale `previous_hash` under PostgreSQL `READ COMMITTED` → Added PostgreSQL transaction-level advisory lock (`pg_advisory_xact_lock`) inside `record_audit_event`.

### 4. `2026-12-06 10:10 – 11:31 IST` — Serverless Deployment, Supabase Storage & Schema Auto-Migration
**Prompt Summary:**
> Configure TrustVault for serverless production hosting with external Supabase PostgreSQL and private object storage (`SupabaseRestPrivateStorage`), resolve cold-start `UndefinedTable: relation "auth_user" does not exist` HTTP 500 errors, and configure WhiteNoise static asset finders.
- **Errors Encountered & Fixed:**
  - `ProgrammingError: relation "auth_user" does not exist` on first serverless boot (`MigrationRecorder.Migration.objects.values_list(...)` raised before `migrate` ran) → Updated `config/wsgi.py` to check `MigrationRecorder(connection).has_table()` under `pg_advisory_lock` and run `call_command("migrate")` once on cold start.
  - Read-only serverless filesystem blocking `LocalPrivateStorage` → Added `SupabaseRestPrivateStorage` (`public: False` private bucket) streaming bytes exclusively through Django.

### 5. `2026-12-06 18:07 IST` — Login Back-Button CSRF `403` Resolution & Navigation Shell
**Prompt Summary:**
> Fix `"Forbidden (403) CSRF verification failed"` when navigating back to `/accounts/login/` after authentication, add a styled `CSRF_FAILURE_VIEW`, and refactor the navigation layout into a responsive left slide-over sidebar.
- **Errors Encountered & Fixed:**
  - Browser Back button served a cached login page holding a pre-login CSRF token after Django rotated session/CSRF tokens on login → Added `@never_cache` on `login_view`/`register_view`, `pageshow` bfcache reload handling, and `templates/403_csrf.html`.

### 6. `2026-12-07 18:53 IST` — UI Accessibility, Autocomplete Overlap & Bluetooth Quick Share
**Prompt Summary:**
> Resolve UI rendering and layout issues across templates: fix the missing My Documents icon (`bi-folder2-lock` missing in Bootstrap Icons 1.11.3), fix transparent recipient autocomplete suggestions overlapping form labels in Manage Access, widen the Audit History action filter dropdown, prevent sidebar toggle from compressing dashboard grids, and integrate OS Web Share / Bluetooth Quick Share strictly for `OWNER`/`DOWNLOAD` documents.
- **Errors Encountered & Fixed:**
  - Missing folder icon due to invalid `bi-folder2-lock` class → Replaced with `bi-folder-fill`.
  - Transparent `#recipientSuggestions` dropdown merging with `Permission Level` below → Wrapped input + menu cleanly and applied opaque `.tv-suggestions-menu` styling.
  - Main dashboard compressing on sidebar toggle → Converted sidebar into a fixed `translateX` slide-over drawer.

### 7. `2026-12-09 14:39 IST` — Dashboard Analytics Charts, Scoped Sharing Controls & Custom Layout/Theme Switcher
**Prompt Summary:**
> Scope the Dashboard **Send** control to display actively shared documents and launch sharing, link **Receive** directly to `Shared With Me`, add Chart.js visualizations for **My Documents**, **Shared With Me**, **Active Grants**, and **Audit Integrity**, and add a live Theme & Layout customizer (`Standard`, `Analytics First`, `Compact Density`).
- **Result:** Implemented `#sendShareModal` + `/sharing/?filter=shared`, integrated Chart.js bar and doughnut charts on the Dashboard, added `templates/partials/theme_layout_modal.html`, and verified all **28 automated tests** pass.

---

## 2. Key Engineering Decisions (Accepted vs. Rejected)

| Decision | Accepted Approach | Rejected Alternative | Reason |
| :--- | :--- | :--- | :--- |
| **File Delivery** | Stream bytes through Django `FileResponse` after live authorization (`stream_view`, `download`). | Public `/media/` URLs or long-lived presigned URLs. | Presigned/public URLs stay valid after revocation, violating **G2 (Immediate Revocation)**. |
| **Unshared Resource Errors** | Return `404` to unshared users and `403` only to shared recipients exceeding their role (`VIEW` calling `DOWNLOAD`). | Returning `403` with document title/owner metadata. | Prevents UUID existence enumeration and filename leakage (`FR-14`). |
| **Audit Tamper-Evidence** | Model `save()`/`delete()`/`update()` guards + read-only Admin + DB `BEFORE UPDATE OR DELETE` triggers + SHA-256 hash chain + `pg_advisory_xact_lock`. | Hiding edit/delete buttons only in templates. | Enforces defense-in-depth for **G5** even against direct ORM or SQL mutations. |
| **Flash Message Storage** | Server-side `SessionStorage`. | Default cookie-backed `FallbackStorage`. | Prevents unconsumed flash messages from persisting across `logout()` or user switches. |
| **Sidebar Drawer** | Fixed slide-over drawer (`position: fixed` + backdrop). | Flex-sibling push sidebar. | Keeps dashboard metrics and chart grids from compressing when toggling navigation. |

---

## 3. Additional Verification Findings & Fixes

1. **Test client flash-message bleed (`test_sec_03`, `test_audit`):** Switching users on a single Django test client exposed unconsumed cookie-backed flash messages; fixed by enforcing `SessionStorage` in `config/settings/base.py` and isolating per-user test clients.
2. **Audit filter metadata scoping (`apps/audit/views.py`):** Restricted `available_actions` dropdown options to `base_qs` so ordinary users only see action types from their own permitted records.
3. **Production `check --deploy` `.env` leakage (`config/settings/prod.py`):** Local `.env` boolean flags previously weakened `SECURE_SSL_REDIRECT` and secure cookie checks; isolated production flags behind `PROD_*` environment overrides so `manage.py check --deploy` passes with zero warnings.
