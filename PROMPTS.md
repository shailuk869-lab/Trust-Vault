
### TrustVault – AI Development Prompts
=======
### Prompt 1: Application Requirements and Project Planning
**Date: 04-12-2026**

Develop a web application named **TrustVault – Secure Document Vault**. It should solve the problem of secure document storage and controlled document sharing.

The application must include:
- User registration and login.
- Secure document upload and storage.
- Document sharing between registered users.
- Permission-based access (View Only and Download).
- Ability to revoke document access immediately.
- Audit trail to record security-related activities.
- Admin access to view audit logs.
- A personal dashboard displaying owned and shared documents.

Provide a complete project requirements document and development plan.

---

### Prompt 2: Technology Stack and Code Generation
**Date: 04-12-2026**

Generate the complete TrustVault application using the following technology stack:

- Backend: Python Django.
- Frontend: HTML, CSS, JavaScript and Bootstrap.
- Database: PostgreSQL.
- Authentication: Django Authentication System.
- Styling: Bootstrap with custom CSS.
- Version Control: Git and GitHub.

Generate the necessary Django models, views, forms, URLs, templates and database configurations. Follow clean coding practices and maintain a modular project structure.

---

### Prompt 3: Application Architecture
**Date: 04-12-2026**

Design the architecture of TrustVault, a secure document management and sharing application.

Organize the application into the following modules:

1. User Authentication and Accounts.
2. Document Upload and Storage.
3. Document Sharing and Permissions.
4. Protected Document Access.
5. Access Revocation.
6. Audit Logging and History.
7. User Dashboard and Document Management.

Explain how the frontend, Django backend and PostgreSQL database communicate. Generate the architecture and folder structure.

---

### Prompt 4: PostgreSQL Database Configuration
**Date: 05-12-2026**

Configure PostgreSQL as the database for the TrustVault Django application.

Create the database and database user, configure database credentials, connect PostgreSQL with Django settings and generate the required database models and migrations.

Ensure that user accounts, uploaded documents, sharing permissions and audit records are stored correctly.

---

### Prompt 5: Implement Application Development Phases
**Date: 05-12-2026**

Develop TrustVault step by step using the following implementation phases:

1. Foundation – Project setup and configuration.
2. Accounts – Registration, login and authentication.
3. Documents – Upload, storage and document management.
4. Sharing – Share documents with registered users.
5. Protected Access – Permission-based viewing and downloading.
6. Audit – Record document activities and maintain audit history.
7. Bootstrap UI – Build a responsive and user-friendly interface.

Implement and test each phase before proceeding to the next one.

---

### Prompt 6: TrustVault UI Theme and Dashboard
**Date: 06-12-2026**

Implement a modern, minimal and professional Bootstrap interface for TrustVault.

Design requirements:
- Midnight purple and dark background theme.
- Dark mode and light mode.
- Custom accent colours.
- Responsive navigation bar.
- Professional sign-in and registration pages.
- User dashboard with document statistics.
- Upload Document and Manage Permissions buttons.
- Send and Receive document-sharing sections.
- History and Bluetooth Quick Share options.
- Vault and Sharing Overview.
- Audit Integrity dashboard.

Maintain a consistent design across all application pages.

---

### Prompt 7: Document Sharing and Security Features
**Date: 07-12-2026**

Implement secure document-sharing functionality in TrustVault.

Allow users to:
- Select documents for sharing.
- Share documents with registered users.
- Assign View Only or Download permissions.
- Manage existing sharing permissions.
- Revoke access when required.
- View documents shared with them.
- Track document-sharing activities.

Ensure that permissions are enforced on the backend and not only through frontend controls.

---

### Prompt 8: Audit Trail and Activity Tracking
**Date: 08-12-2026**

Implement an audit logging system for TrustVault.

Record security-related activities such as:
- User login and logout.
- Document uploads.
- Document sharing.
- Document access.
- Document downloads.
- Permission changes.
- Access revocation.

Provide an audit history interface and display audit integrity information on the dashboard.

---

### Prompt 9: Application Testing and Bug Fixing
**Date: 09-12-2026**

Test the complete TrustVault application and identify errors in authentication, document uploading, sharing, permissions and audit logging.

Fix backend, frontend and database integration issues. Verify that users can access only documents they own or have been authorized to access.

Ensure that the application works correctly before deployment.

---

### Prompt 10: GitHub and Cloud Deployment
**Date: 10-12-2026**

Prepare the TrustVault Django application for public deployment.

Configure the production environment, dependencies, environment variables, PostgreSQL connection, static files and production server settings.

Prepare the GitHub repository with:
- README.md
- requirements.txt
- PROMPTS.md
- Project source code.

Deploy the application and resolve any build or runtime errors.

---

### Prompt 11: Final Application Verification
**Date: 11-12-2026**

Perform a final verification of the deployed TrustVault application.

Check the following:
- Sign-in and account authentication.
- Dashboard functionality.
- Document uploading.
- Document sharing.
- Permission management.
- Document access and revocation.
- Sharing history.
- Bluetooth Quick Share interface.
- Audit integrity information.
- Dark and light theme interface.

Ensure that all major features work correctly and that the application is accessible through its public deployment link.

---

## Key Engineering Decisions (Accepted vs. Rejected)

| Decision | Accepted Approach | Rejected Alternative | Reason |
| :--- | :--- | :--- | :--- |
| **File Delivery** | Stream bytes through Django `FileResponse` after live authorization (`stream_view`, `download`). | Public `/media/` URLs or long-lived presigned URLs. | Presigned/public URLs stay valid after revocation, violating **G2 (Immediate Revocation)**. |
| **Unshared Resource Errors** | Return `404` to unshared users and `403` only to shared recipients exceeding their role (`VIEW` calling `DOWNLOAD`). | Returning `403` with document title/owner metadata. | Prevents UUID existence enumeration and filename leakage (`FR-14`). |
| **Audit Tamper-Evidence** | Model `save()`/`delete()`/`update()` guards + read-only Admin + DB `BEFORE UPDATE OR DELETE` triggers + SHA-256 hash chain + `pg_advisory_xact_lock`. | Hiding edit/delete buttons only in templates. | Enforces defense-in-depth for **G5** even against direct ORM or SQL mutations. |
| **Flash Message Storage** | Server-side `SessionStorage`. | Default cookie-backed `FallbackStorage`. | Prevents unconsumed flash messages from persisting across `logout()` or user switches. |
| **Sidebar Drawer** | Fixed slide-over drawer (`position: fixed` + backdrop). | Flex-sibling push sidebar. | Keeps dashboard metrics and chart grids from compressing when toggling navigation. |

---

## Issues Caught & Corrections Made During Verification

1. **Test client flash-message bleed (`test_sec_03`, `test_audit`):** Switching users on a single Django test client exposed unconsumed cookie-backed flash messages; fixed by enforcing `SessionStorage` in `config/settings/base.py` and isolating per-user test clients.
2. **Audit filter metadata scoping (`apps/audit/views.py`):** Restricted `available_actions` dropdown options to `base_qs` so ordinary users only see action types from their own permitted records.
3. **Production `check --deploy` `.env` leakage (`config/settings/prod.py`):** Local `.env` boolean flags previously weakened `SECURE_SSL_REDIRECT` and secure cookie checks; isolated production flags behind `PROD_*` environment overrides so `manage.py check --deploy` passes with zero warnings.
4. **PostgreSQL `READ COMMITTED` audit hash-chain concurrency (`apps/audit/services.py`):** Added PostgreSQL transaction-level advisory locking (`pg_advisory_xact_lock`) inside `record_audit_event` so concurrent workers serialize chain appends cleanly.
5. **Serverless first-boot `UndefinedTable: relation "auth_user" does not exist` (`config/wsgi.py`):** Updated `_ensure_vercel_migrations()` to check `MigrationRecorder(connection).has_table()` under an advisory lock before running `call_command("migrate")`.
6. **Login Back-button CSRF `403` (`apps/accounts/views.py`, `templates/403_csrf.html`):** Added `@never_cache` on `login_view`/`register_view`, `pageshow` bfcache reload handling, and a styled `CSRF_FAILURE_VIEW`.
7. **Missing folder icon & autocomplete overlap (`templates/`, `static/css/app.css`):** Replaced invalid `bi-folder2-lock` with `bi-folder-fill` and applied opaque `.tv-suggestions-menu` styling beneath the recipient input.
