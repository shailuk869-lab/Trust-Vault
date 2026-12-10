# Development Prompts & Engineering Log (`PROMPTS.md`)

This log records the chronological prompts used to design, build, secure, deploy, and refine **TrustVault**, along with exact dates, architectural decisions, and real issues caught and fixed during development.

---

## 1. Chronological Prompts Used (With Dates)

### Prompt 1 — `2026-12-04 11:03 IST` — Environment Inspection & PRD Architecture Plan
> *"I want to develop a complete web application named TrustVault – Secure Document Sharing System. I have attached my TrustVault Product Requirements Document (PRD). Read the entire document carefully before writing any code. ... First, inspect my local environment, read the PRD, and present the implementation plan. Do not generate the entire application in one attempt."*
- **Outcome:** Inspected local Python/Git/PostgreSQL environment, analyzed all functional and security requirements (`FR-01`–`FR-14`, `G1`–`G5`, `SEC-01`–`SEC-12`), designed the modular Django app architecture (`accounts`, `documents`, `sharing`, `audit`, `core`), and initialized the Phase 1 project foundation (`config/`, `.venv`, `.env.example`, `.gitignore`).

### Prompt 2 — `2026-12-04 11:49 IST` — Autonomous Full-Stack & Security Implementation
> *"AUTONOMOUS DEVELOPMENT MODE – TRUSTVAULT. Independently develop my complete TrustVault application using the attached PRD. Implement authentication and authorization, private document uploads, document sharing and VIEW/DOWNLOAD permissions, immediate access revocation, owner-only operations, tamper-evident audit logging, automated tests, security verification against all five guarantees, and documentation."*
- **Outcome:** Built all 5 Django apps, PostgreSQL models and migrations, centralized deny-by-default authorization (`apps/core/permissions.py`), private file streaming, SHA-256 hash-chained `AuditLog` with database immutability triggers (`0002_audit_immutability_trigger.py`), Bootstrap 5 UI, Docker/cloud deployment config, `README.md`, `THREATS.md`, and automated tests covering `SEC-01` through `SEC-12`.

### Prompt 3 — `2026-12-05 22:53 IST` — Dark Mode & Purple UI Theme
> *"Help me change the styles of the web page: Darkmode and purple."*
- **Outcome:** Updated `static/css/app.css` and all templates to Bootstrap 5.3 dark mode (`data-bs-theme="dark"`) with an obsidian-violet and electric-purple palette, high-contrast inputs, purple action buttons, and dark-consistent tables, cards, and dropzone styling.

### Prompt 4 — `2026-12-06 10:10 IST` — Vercel Serverless Deployment with Supabase PostgreSQL & Private Storage
> *"Deploy my project in versel on your own like before you deployed in render."*
- **Outcome:** Added `vercel.json`, WSGI entrypoint export (`app = application` in `config/wsgi.py`), first-boot migration verification (`_ensure_vercel_migrations`), `SupabaseRestPrivateStorage` (`public: False` private bucket streaming through Django), and verified live Vercel hosting connected to Supabase PostgreSQL.

### Prompt 5 — `2026-12-06 12:40 – 18:07 IST` — Official Left Sidebar, 3-Dash Toggle & Login Back-Button CSRF Fix
> *"change navbar into leftside of the website, make it look official; keep the leftside bar closing & opening option also; after signing in i come back and again i clicked on sign in, then its showing Forbidden (403) CSRF verification failed; instead of showing toggle left-side bar symbol show 3 dashes (options) to open the left side bar."*
- **Outcome:** Replaced the top navbar with an official left sidebar navigation shell, updated the open trigger to the 3-dash (`☰`) icon, added `@never_cache` + `pageshow` bfcache reload on `login_view`/`register_view`, and added a styled `CSRF_FAILURE_VIEW` (`templates/403_csrf.html`).

### Prompt 6 — `2026-12-07 15:17 – 18:53 IST` — Quick Share Dashboard Actions, Non-Compressing Drawer, Metadata Visibility & Bluetooth Quick Share
> *"Create quick-share style options in the dashboard; show View, Download, and Share clearly under uploaded documents; fix My Documents icon; stop the dashboard from compressing when opening the left sidebar; replace close sidebar with an 'X' mark without container borders; show Owner, Permission, Shared On, and Actions visibly in My Documents and Shared With Me; make Choose File clearly visible; add Bluetooth Quick Share; fix merging email suggestions in Manage Access and widen All Actions in Audit History."*
- **Outcome:** Converted the sidebar into a fixed non-compressing slide-over drawer with borderless `☰` and `X` controls, fixed `bi-folder-fill` across all views, added opaque dropdown styling in `Manage Access`, widened the Audit History action filter, unified purple action buttons, styled `input[type="file"]::file-selector-button`, and added the authorized `Bluetooth Quick Share` modal (`OWNER` / `DOWNLOAD` only).

### Prompt 7 — `2026-12-08 21:07 & 2026-12-09 14:39 IST` — Send/Receive Filtering, Dashboard Charts & Custom Theme/Layout Switcher
> *"In dashboard the 'send' symbol should show only shared documents and used to share, 'receive' should show shared with me documents only. In dashboard show the graphical representations of My documents, shared with me, active grants, audit integrity. Change the theme into custom layout change."*
- **Outcome:** Updated **Send** to open `#sendShareModal` (listing only actively shared documents + share picker + `/sharing/?filter=shared`), linked **Receive** to Shared With Me only, added Chart.js bar and doughnut charts for **My Documents**, **Shared With Me**, **Active Grants**, and **Audit Integrity**, and added the live **Layout & Theme** customizer (`templates/partials/theme_layout_modal.html`).

### Prompt 8 — `2026-12-10 18:50 IST` — Prompt History Documentation Update
> *"i need to store at least 5 prompts in prompts.md file which i have used to build this trust vault. when i used those prompts with dates."*
- **Outcome:** Recorded the full chronological prompt history with dates, technical outcomes, and verification fixes in `PROMPTS.md`.

---

## 2. Decisions Accepted vs. Rejected

| Decision | Accepted Approach | Rejected Alternative | Reason |
| :--- | :--- | :--- | :--- |
| **File Delivery** | Stream bytes through Django `FileResponse` after live authorization (`stream_view`, `download`). | Redirecting to public `/media/` URLs or long-lived S3/Supabase presigned URLs. | Presigned/public URLs remain valid after revocation, violating **G2 (Immediate Revocation)**. |
| **Error Handling for Unshared Users** | Return `404` for unshared users and `403` only for authenticated recipients exceeding their role (`VIEW` calling `DOWNLOAD` or non-owner calling `SHARE`). | Returning `403` with filename/owner details on unshared IDs. | Prevents document existence enumeration and filename leakage (`FR-14`). |
| **Audit Immutability** | Combine ORM `save()`/`delete()`/`update()` guards, read-only Admin, PostgreSQL/SQLite `BEFORE UPDATE OR DELETE` triggers, SHA-256 hash chain, and external anchor file. | Relying solely on hiding edit/delete UI buttons. | Satisfies defense-in-depth for **G5**. |
| **Flash Message Storage** | Server-side `SessionStorage` (`django.contrib.messages.storage.session.SessionStorage`). | Default `FallbackStorage` (cookie-backed). | Prevents unconsumed flash messages (which can include document names) from persisting across `logout()` or shared-browser session switches. |
| **Left Sidebar Layout** | Fixed slide-over drawer (`position: fixed` + backdrop). | Flex sibling push sidebar. | Prevents Dashboard cards and tables from compressing or shifting horizontally when toggling the menu. |

---

## 3. Issues Caught & Corrections Made During Verification

1. **Flash message cookie leakage across simulated user switches (`test_sec_03`, `test_audit`):**
   - *Finding:* `FallbackStorage` stored flash messages in a cookie that remained unconsumed across user switches in tests.
   - *Fix:* Switched `MESSAGE_STORAGE` to `SessionStorage` in `config/settings/base.py` so flash messages bind to the server-side session and flush on `logout`.
2. **Global action dropdown leakage in Audit History (`apps/audit/views.py`):**
   - *Finding:* The action filter dropdown initially queried distinct actions globally across all `AuditLog` rows.
   - *Fix:* Scoped `available_actions` to `base_qs` (the user's own or owned-document events).
3. **PostgreSQL `READ COMMITTED` audit hash-chain concurrency (`apps/audit/services.py`):**
   - *Finding:* `SELECT ... ORDER BY id DESC LIMIT 1 FOR UPDATE` does not serialize concurrent inserts when the table is empty or growing across workers.
   - *Fix:* Added PostgreSQL transaction-level advisory locking (`pg_advisory_xact_lock`) inside `transaction.atomic()` in `record_audit_event`.
4. **Login Back-button `403 CSRF verification failed` (`apps/accounts/views.py`):**
   - *Finding:* Pressing browser Back after login showed a cached pre-login form with a pre-rotation CSRF token.
   - *Fix:* Added `@never_cache` to `login_view`/`register_view`, `pageshow` bfcache reload handling, and a styled `CSRF_FAILURE_VIEW` (`templates/403_csrf.html`).
5. **Vercel first-boot `django_migrations` detection (`config/wsgi.py`):**
   - *Finding:* Querying `MigrationRecorder.Migration` before `django_migrations` existed threw `UndefinedTable` inside an exception block.
   - *Fix:* Switched to `recorder.has_table()` prior to checking applied migrations.
6. **Missing folder icon & transparent autocomplete overlap (`templates/`, `static/css/app.css`):**
   - *Finding:* `bi-folder2-lock` is not in Bootstrap Icons 1.11.3, and transparent `.list-group-item` caused `#recipientSuggestions` text to merge with fields below.
   - *Fix:* Replaced `bi-folder2-lock` with `bi-folder-fill` and added opaque `.tv-suggestions-menu` styling directly under the recipient input.
