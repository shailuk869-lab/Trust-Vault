# Development Prompts & Engineering Log (`PROMPTS.md`)

This log documents the key prompts, architectural decisions, issues caught during automated verification, and corrections applied while building **TrustVault**.

---

## 1. Prompts Used

1. **PRD & Kickoff Prompt:**
   - Requested full inspection of the local environment, strict adherence to the TrustVault PRD v1.0, modular Django architecture (`accounts`, `documents`, `sharing`, `audit`, `core`), Bootstrap 5 UI, PostgreSQL + private storage, and zero fabricated test/deployment claims.
2. **Autonomous End-to-End Build Prompt:**
   - Directed incremental module-by-module implementation across all 9 PRD phases (Foundation → Accounts → Documents → Sharing → Protected Access → Audit → Bootstrap UI → Hardening & Deployment → Documentation) with automated security tests for guarantees **G1–G5** (`SEC-01` through `SEC-12`).

---

## 2. Decisions Accepted vs. Rejected

| Decision | Accepted Approach | Rejected Alternative | Reason |
| :--- | :--- | :--- | :--- |
| **File Delivery** | Stream bytes through Django `FileResponse` after live authorization (`stream_view`, `download`). | Redirecting to public `/media/` URLs or long-lived S3 presigned URLs. | Presigned/public URLs remain valid after revocation, violating **G2 (Immediate Revocation)**. |
| **Error Handling for Unshared Users** | Return `404` for unshared users and `403` only for authenticated recipients exceeding their role (`VIEW` calling `DOWNLOAD` or non-owner calling `SHARE`). | Returning `403` with filename/owner details on unshared IDs. | Prevents document existence enumeration and filename leakage (`FR-14`). |
| **Audit Immutability** | Combine ORM `save()`/`delete()`/`update()` guards, read-only Admin, PostgreSQL/SQLite `BEFORE UPDATE OR DELETE` triggers, SHA-256 hash chain, and external anchor file. | Relying solely on hiding edit/delete UI buttons. | Satisfies defense-in-depth for **G5**. |
| **Flash Message Storage** | Server-side `SessionStorage` (`django.contrib.messages.storage.session.SessionStorage`). | Default `FallbackStorage` (cookie-backed). | Prevents unconsumed flash messages (which can include document names) from persisting across `logout()` or shared-browser session switches. |

---

## 3. Issues Caught & Corrections Made During Verification

1. **Flash message cookie leakage across simulated user switches (`test_sec_03`, `test_audit`):**
   - *Finding:* Automated negative test `test_sec_03_id_manipulation_by_unshared_user_denied_without_leaking_filename` failed because Django's default `FallbackStorage` stored the owner's `"confidential.pdf uploaded"` flash message in a cookie that remained unconsumed when the test switched users on the same client.
   - *Fix:* Switched `MESSAGE_STORAGE` to `SessionStorage` in `config/settings/base.py` so flash messages are strictly bound to the server-side user session and destroyed on `logout`, and isolated test clients per user.
2. **Global action dropdown leakage in Audit History (`apps/audit/views.py`):**
   - *Finding:* The action filter dropdown initially queried distinct actions across all `AuditLog` rows globally instead of the signed-in user's permitted queryset.
   - *Fix:* Scoped `available_actions` to `base_qs` (the user's own/owned-document events).
3. **Transactional anchor execution during Django `TestCase`:**
   - *Finding:* `transaction.on_commit()` callbacks do not fire inside `TestCase`'s outer rolled-back transaction unless captured explicitly.
   - *Fix:* Kept `transaction.on_commit()` in production code (so rolled-back transactions never pollute the external anchor) and verified anchor generation using `self.captureOnCommitCallbacks(execute=True)` in `tests/test_audit.py`.
4. **Local PostgreSQL availability check:**
   - *Finding:* `psql` and TCP `127.0.0.1:5432` were not active on the workstation during autonomous execution.
   - *Fix:* Kept `local.py` and `prod.py` strictly configured for PostgreSQL, added `docker-compose.yml` for one-command PostgreSQL + Django startup, and added an explicit `config.settings.test_sqlite` test module (with matching SQLite `BEFORE UPDATE` / `BEFORE DELETE` immutability triggers) so all 22 automated functional and security tests could be executed and verified.
