# TrustVault -- AI Prompts Documentation
This document records the AI prompts used during the development of
TrustVault, including the purpose of each prompt, the expected AI
output, improvements needed, and the actions taken during development.

## Prompt 1 -- TrustVault Requirements
Date: 2026-12-04
Prompt Asked:
Help me understand and define the requirements for my project,
TrustVault -- Secure Document Sharing System. Explain the problem statement, main objectives, target users, and essential functional and non-functional requirements. Include secure user authentication, private document storage, document management, permission-based sharing, access revocation, and audit logging. Organize the requirements clearly so I can use them as the foundation for development.
What AI Produced:
AI helped break down the project problem statement and identify the main application features, user needs, security requirements, and developmentscope.
What Was Wrong or Needed Improvement:
The initial requirements needed to be translated into a practical development plan and aligned with the selected technology stack.
What I Did Instead:
I used the requirements as the project foundation and focused the application on secure document storage, controlled sharing, protected access, and tracking document-related activities.
Commit Link: To be added after the corresponding GitHub commit.
---
## Prompt 2 -- Generate Code Based on the Technology Stack
Date: 2026-12-04
Prompt Asked:
Generate the TrustVault application code based on the following
technology stack:
Backend: Python and Django
Frontend: HTML, CSS, Bootstrap, and JavaScript
Database: PostgreSQL
Authentication: Django authentication system
Architecture: Django project with separate apps/modules for the main features Provide the implementation step by step. Generate the required project structure, Django models, views, URLs, forms, templates, database configuration, and supporting code. Explain where each file should be created and provide commands to install dependencies and run the application locally. Keep the code beginner-friendly and make sure the components work together.
What AI Produced:
AI generated implementation guidance and code examples for the Django application, including backend components, frontend templates, and database integration.
What Was Wrong or Needed Improvement:
Generated code and configuration needed to be checked against the actual project structure, installed package versions, and PostgreSQL settings.Some parts required integration and debugging before they could run together.
What I Did Instead:
I followed the implementation in stages, placed code in the appropriate Django files, configured the environment, and tested the application locally while correcting errors.
Commit Link: To be added after the corresponding GitHub commit.
---
Prompt 3 -- TrustVault Application Architecture
Date: 2026-12-04
Prompt Asked:
Design the application architecture for TrustVault -- Secure Document
Sharing System using Django, Bootstrap, and PostgreSQL. Explain the overall system architecture and the responsibilities of each layer:
presentation layer, application/backend layer, authentication and authorization, document storage and management, sharing and access-control logic, audit logging, and database layer. Show how the components interact when a user uploads a document, shares it with another user, accesses a shared document, or revokes access. Recommend a clear Django project and app structure that is suitable for a beginner to implement.
What AI Produced:
AI provided an architectural outline describing the frontend, Django
backend, database, authentication, document handling, sharing workflow,
and audit-related components.
What Was Wrong or Needed Improvement:
The architecture needed to be mapped to the actual Django project
folders and implemented in a manageable order. Security and permission
checks also needed to be considered across the relevant workflows.
What I Did Instead:
I used the architecture as a guide for organizing the project and implementing the features in separate development phases.
Commit Link: To be added after the corresponding GitHub commit.
---
## Prompt 4 -- PostgreSQL Database Creation and Configuration
Date: 2026-12-04 to 2026-12-05
Prompt Asked:
Guide me step by step to create and configure a PostgreSQL database for my TrustVault Django project on Windows using the VS Code terminal.Explain how to check that PostgreSQL is installed and running, open the PostgreSQL command-line tool, create a database and database user, grant the required privileges, and connect Django to the database. Show the required Django database settings and explain how to run migrations and verify that the connection works. Do not expose database passwords or other secrets in source control.
What AI Produced:
AI provided PostgreSQL setup commands and guidance for creating a database and user, configuring Django's database connection, and running migrations.
What Was Wrong or Needed Improvement:
The commands and database settings had to match the PostgreSQL installation and credentials available in the local Windows environment.
The connection also needed to be verified from Django.
What I Did Instead:
I executed the PostgreSQL commands in the VS Code terminal, configured the database connection in the Django settings, and checked that the TrustVault application could connect to the database.
Commit Link: To be added after the corresponding GitHub commit.
---

## Prompt 5 -- Development Phases and Feature Implementation
Date: 2026-12-05 to 2026-12-09
Prompt Asked:
Break down the development of TrustVault -- Secure Document Sharing System into the following implementation phases, and guide me through them in order:
Foundation: Set up the Django project, environment,configuration, and base structure.
Accounts: Implement user registration, login, logout, and authentication.
Documents: Implement secure document upload, storage, listing,viewing, and management.
Sharing: Implement permission-based document sharing between users.
Protected Access: Enforce authorization checks so only permitted users can access shared documents; support access revocation.
Audit: Record important activities such as uploads, sharing,access, and revocation in an audit log.
Bootstrap UI: Build a clean, responsive interface using Bootstrap and integrate the application features into the user
interface.For every phase, provide the objective, files to create or update, code,
terminal commands, database changes, and testing steps. Complete and verify one phase before moving to the next. Keep the implementation beginner-friendly and consistent with the Django, Bootstrap, and PostgreSQL technology stack.
What AI Produced:
AI organized the application work into a phased development sequence,
helping separate the foundation, account management, document features,
sharing, protected access, audit logging, and user interface work.
What Was Wrong or Needed Improvement:
The phases needed to be followed in sequence, with each feature
integrated and tested against the existing codebase. Security checks
needed to be applied to the actual document access and sharing
workflows, not only to the interface.
What I Did Instead:
I used the phases as the development roadmap and worked through the
application step by step, testing the functionality and resolving issues
as they appeared.
Commit Link: To be added after the corresponding GitHub commit.
---

Responsible AI Usage: 
AI was used as a development assistant to explain requirements, suggest architecture, generate code, and troubleshoot configuration issues.Generated code was reviewed, adapted to the project structure, and tested during implementation. AI-generated output was not treated as automatically correct. Security-sensitive features, database operations,and access-control behavior required particular attention and verification.

GitHub Commit References:
Add the relevant GitHub commit URL to the Commit Link field in each
prompt section after committing that part of the project.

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
