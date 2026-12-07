# Implementation Report: Dr. NGPIT Function Requirement System

**Branch:** `opt/audit-remediation` (branched from `main` at `0daf7f5`)  
**Date:** 2026-12-07  
**Pre-Edit Database Backup:** `backups/db.sqlite3.backup_20261207` (SHA-256: `7DCE79DD4610A34D60FDEF8ABE2B43FFDDA6DE4B25A9A6AF5A8E7EE7A62C1FE7`)

---

## 1. Changes Implemented

### Phase P0 — Critical Security, Data Integrity & Functionality
- **Startup & Seed Security ([backend/start.sh](file:///d:/Coding/Projects/Personal/function/backend/start.sh), [backend/departments/management/commands/seed_data.py](file:///d:/Coding/Projects/Personal/function/backend/departments/management/commands/seed_data.py)):**
  - Removed automatic `python manage.py seed_data` execution from `backend/start.sh`.
  - Guarded all `set_password(...)` and `.save()` calls inside `if created:` in `seed_data.py` so re-running the command never resets existing user passwords; added HOD existence guard before creating `HOD` records.
- **Production Settings & CORS ([backend/function_requirement_system/settings.py](file:///d:/Coding/Projects/Personal/function/backend/function_requirement_system/settings.py)):**
  - Defaulted `DEBUG` to `False`; required `SECRET_KEY` env var when `DEBUG=False` (except safe CLI utilities like `migrate`, `makemigrations`, `sqlmigrate`, `collectstatic`, `test`, `check`, `showmigrations`).
  - Restricted `ALLOWED_HOSTS` default from `'*'` to `'localhost,127.0.0.1'` (plus `RENDER_EXTERNAL_HOSTNAME` when present).
  - Configured `CORS_ALLOW_ALL_ORIGINS` (default `False`) and `CORS_ALLOWED_ORIGINS` from environment variables (with local Vite origin fallback only when `DEBUG=True`).
- **Auth Rate Limiting, Password Validation & JWT Lifecycle ([backend/function_requirement_system/api/views.py](file:///d:/Coding/Projects/Personal/function/backend/function_requirement_system/api/views.py), [backend/function_requirement_system/api/views_users.py](file:///d:/Coding/Projects/Personal/function/backend/function_requirement_system/api/views_users.py), [frontend/src/AuthContext.jsx](file:///d:/Coding/Projects/Personal/function/frontend/src/AuthContext.jsx), [frontend/src/api.js](file:///d:/Coding/Projects/Personal/function/frontend/src/api.js)):**
  - Added DRF `AnonRateThrottle` (`60/minute`), `UserRateThrottle` (`300/minute`), and `LoginRateThrottle` (`10/minute`) on `CustomTokenObtainPairView`.
  - Enforced Django `validate_password()` in `UserViewSet.change_password` and removed plaintext default passwords from `UserViewSet.reset_password` API responses.
  - Updated `AuthContext.jsx` to store `refresh_token`, validate JWT `exp` on load, and added a single-flight `401` refresh/logout interceptor in `api.js`.
- **Historical Data Protection & User Management ([backend/requests/models.py](file:///d:/Coding/Projects/Personal/function/backend/requests/models.py), [backend/function_requirement_system/api/serializers.py](file:///d:/Coding/Projects/Personal/function/backend/function_requirement_system/api/serializers.py), [backend/function_requirement_system/api/views_users.py](file:///d:/Coding/Projects/Personal/function/backend/function_requirement_system/api/views_users.py), [frontend/src/pages/ManageStaff.jsx](file:///d:/Coding/Projects/Personal/function/frontend/src/pages/ManageStaff.jsx)):**
  - Changed `FunctionRequest.faculty` from `on_delete=models.CASCADE` to `on_delete=models.PROTECT`.
  - Refactored `UserViewSet.update` to update `Faculty.department` in place via `update_or_create`, preserve existing `Faculty` profiles on HOD promotion, re-fetch updated relations (`get_queryset().get(...)`) before serializing, and return `400 Bad Request` on invalid department or HOD uniqueness conflict.
  - Refactored `UserViewSet.destroy` to soft-deactivate (`is_active=False`) users with historical `FunctionRequest` records instead of deleting them; guarded missing `hod_profile` in `get_queryset`.
  - Added `department_id` to `UserSerializer` and wired pre-population in `ManageStaff.jsx`.
- **Request Creation Permissions ([frontend/src/App.jsx](file:///d:/Coding/Projects/Personal/function/frontend/src/App.jsx), [backend/requests/permissions.py](file:///d:/Coding/Projects/Personal/function/backend/requests/permissions.py), [backend/requests/api_views.py](file:///d:/Coding/Projects/Personal/function/backend/requests/api_views.py)):**
  - Restricted `/new-request` route to `FACULTY` only, enforced `user.role == 'FACULTY'` for `create` in `IsFacultyOwner` and `FunctionRequestViewSet.create`, and validated `faculty_profile` existence in `perform_create`.
- **Workflow Integrity & Hall Management ([backend/requests/api_views.py](file:///d:/Coding/Projects/Personal/function/backend/requests/api_views.py), [backend/requests/serializers.py](file:///d:/Coding/Projects/Personal/function/backend/requests/serializers.py), [frontend/src/pages/EditRequest.jsx](file:///d:/Coding/Projects/Personal/function/frontend/src/pages/EditRequest.jsx), [frontend/src/pages/ManageHalls.jsx](file:///d:/Coding/Projects/Personal/function/frontend/src/pages/ManageHalls.jsx)):**
  - Enforced role-aligned workflow stage checks in `reject()`, `return_for_correction()`, and `cancel_request()`, preventing rejection of `APPROVED`/`REJECTED`/`CANCELLED` requests and double-returns overwriting `previous_status`.
  - Required `venue` assignment before Management `approve()`.
  - Normalized `HH:MM`/`HH:MM:SS` time strings and booleans in `check_unauthorized_edits()`, filtered `EditRequest.jsx` payloads by role permissions, and enforced hall capacity + date range validation on both `PUT` and `PATCH`.
  - Aligned `ManageHalls.jsx` with `SeminarHall` (`hall_name`, `capacity`, `location`, `facilities`).

### Phase P1 — Performance Optimization
- **N+1 Query Elimination:** Added `select_related('faculty__user', 'department', 'venue')` and `prefetch_related(..., Prefetch('approval_logs', ...))` in `FunctionRequestViewSet`, and `select_related('faculty_profile__department', 'hod_profile__department')` in `UserViewSet`.
- **Split Serializers, Pagination & Stats Endpoint ([backend/function_requirement_system/api/pagination.py](file:///d:/Coding/Projects/Personal/function/backend/function_requirement_system/api/pagination.py), [backend/requests/serializers.py](file:///d:/Coding/Projects/Personal/function/backend/requests/serializers.py), [backend/requests/api_views.py](file:///d:/Coding/Projects/Personal/function/backend/requests/api_views.py)):**
  - Split `FunctionRequestSerializer` into `FunctionRequestListSerializer`, `PublicCalendarRequestSerializer` (for `?all_approved=true`, omitting `organizer_contact` and `approval_logs`), and `FunctionRequestDetailSerializer` (with backward-compatible alias).
  - Enabled `StandardResultsSetPagination` (`page_size=25`, `page_size_query_param='page_size'`, `max_page_size=200`).
  - Added `GET /api/v1/requests/stats/` using SQL `Count` aggregation and updated `Dashboard.jsx`, `MyRequests.jsx`, `ApprovalQueue.jsx`, `EventTracker.jsx`, `ManageStaff.jsx`, `ManageHalls.jsx`, `ManageDepartments.jsx`, `NewRequest.jsx`, `EditRequest.jsx`, and `ViewRequest.jsx`.
- **Database Indexes & SQL Hall Availability ([backend/requests/utils.py](file:///d:/Coding/Projects/Personal/function/backend/requests/utils.py), [backend/function_requirement_system/api/views_core.py](file:///d:/Coding/Projects/Personal/function/backend/function_requirement_system/api/views_core.py)):**
  - Added DB indexes on `FunctionRequest` (`status`, `start_date`, `-created_at`, composite `(venue, status, start_date, end_date)`), `User` (`role`, `email`), and `ApprovalLog` (`timestamp`).
  - Moved `SeminarHallViewSet.available()` overlap filtering into SQL via shared `get_overlapping_venue_requests()` (handling `NULL` `end_date` and excluding `DRAFT`/`REJECTED`/`CANCELLED` and `exclude_request_id`).
  - Wrapped `approve()` and `confirm_booking()` double-booking checks in `transaction.atomic()` with `select_for_update()` locking on `SeminarHall` and `FunctionRequest`.
- **Frontend Optimization ([frontend/src/App.jsx](file:///d:/Coding/Projects/Personal/function/frontend/src/App.jsx), [frontend/src/utils/cache.js](file:///d:/Coding/Projects/Personal/function/frontend/src/utils/cache.js), [frontend/src/utils/pagination.js](file:///d:/Coding/Projects/Personal/function/frontend/src/utils/pagination.js)):**
  - Removed dead `EventCalendar.jsx` import and added `React.lazy` + `Suspense` route splitting.
  - Added 60s TTL lookup cache (`fetchCachedList` / `invalidateCache`) for halls and departments.
  - Added 300ms debounce + `AbortController` cancellation for `halls/available/` and `submitting` locks in `NewRequest.jsx` and `EditRequest.jsx`.

### Phase P2 — Storage, Dependencies, Correctness & Reliability
- **Media Archival:** Archived all 30 orphaned IQAC files (`13,794,745` bytes) outside active `media/` to `media_archive/2026-12-07_orphaned_iqac_media/` with SHA-256 `manifest.json` verification. Originals in `backend/media/` are preserved pending deletion approval.
- **Dependency & Dead-Code Cleanup:**
  - Replaced `pandas` with `openpyxl` in `UserViewSet.bulk_add` (adding `.xlsx` validation, 5 MB limit, and preloaded lookup sets); removed `numpy`, `pandas`, and `pillow` from `backend/requirements.txt`.
  - Retired empty `event_documents` from `INSTALLED_APPS`.
  - Uninstalled `moment` and `react-big-calendar` (28 npm packages removed) and deleted `EventCalendar.jsx`, `hero.png`, `react.svg`, and `vite.svg`.
- **Frontend Correctness & ESLint Cleanup:**
  - Added `department_name` to list/calendar serializers (`EventTracker.jsx`), fixed `Dashboard.jsx` & `MyRequests.jsx` status classification (`CANCELLED` / `RETURNED_FOR_CORRECTION`), fixed Step 7 summary fields in `NewRequest.jsx`/`EditRequest.jsx`, fixed `ViewRequest.jsx` resource rendering & slot availability dropdown, revoked `Blob` URLs (`URL.revokeObjectURL`), added mobile responsive `.form-grid-2` and `.table-responsive` wrappers in `index.css`, and resolved all 46 ESLint issues (`0 errors, 0 warnings`).
- **Reliability:** Added `ThreadPoolExecutor` asynchronous dispatch for real SMTP emails (`EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'`) in [backend/requests/notifications.py](file:///d:/Coding/Projects/Personal/function/backend/requests/notifications.py) and configured Gunicorn `gthread` workers (`2` workers, `4` threads) in `backend/start.sh`.

---

## 2. Files Modified, Created, and Deleted

| Action | Files |
| :--- | :--- |
| **Modified (Backend)** | `.gitignore`, `backend/requirements.txt`, `backend/start.sh`, `backend/function_requirement_system/settings.py`, `backend/function_requirement_system/api/serializers.py`, `backend/function_requirement_system/api/views.py`, `backend/function_requirement_system/api/views_core.py`, `backend/function_requirement_system/api/views_users.py`, `backend/accounts/models.py`, `backend/accounts/tests.py`, `backend/approvals/models.py`, `backend/departments/management/commands/seed_data.py`, `backend/departments/tests.py`, `backend/halls/tests.py`, `backend/requests/models.py`, `backend/requests/permissions.py`, `backend/requests/serializers.py`, `backend/requests/api_views.py`, `backend/requests/utils.py`, `backend/requests/notifications.py`, `backend/requests/tests.py` |
| **Created (Backend)** | `backend/function_requirement_system/api/pagination.py`, `backend/accounts/migrations/0004_alter_user_options_user_user_role_idx_and_more.py`, `backend/approvals/migrations/0002_approvallog_applog_timestamp_idx.py`, `backend/requests/migrations/0008_alter_functionrequest_faculty.py`, `backend/requests/migrations/0009_functionrequest_req_status_idx_and_more.py` |
| **Modified (Frontend)** | `frontend/package.json`, `frontend/package-lock.json`, `frontend/src/App.jsx`, `frontend/src/AuthContext.jsx`, `frontend/src/api.js`, `frontend/src/index.css`, `frontend/src/components/ApprovalButtons.jsx`, `frontend/src/components/Layout.jsx`, `frontend/src/components/Sidebar.jsx`, `frontend/src/components/StatusBadge.jsx`, `frontend/src/components/Stepper.jsx`, `frontend/src/components/Timeline.jsx`, `frontend/src/pages/ApprovalQueue.jsx`, `frontend/src/pages/ChangePassword.jsx`, `frontend/src/pages/Dashboard.jsx`, `frontend/src/pages/EditRequest.jsx`, `frontend/src/pages/EventTracker.jsx`, `frontend/src/pages/Login.jsx`, `frontend/src/pages/ManageDepartments.jsx`, `frontend/src/pages/ManageHalls.jsx`, `frontend/src/pages/ManageStaff.jsx`, `frontend/src/pages/MyRequests.jsx`, `frontend/src/pages/NewRequest.jsx`, `frontend/src/pages/ViewRequest.jsx` |
| **Created (Frontend)** | `frontend/src/authContextObj.js`, `frontend/src/utils/cache.js`, `frontend/src/utils/pagination.js` |
| **Deleted (Frontend)** | `frontend/src/pages/EventCalendar.jsx`, `frontend/src/assets/hero.png`, `frontend/src/assets/react.svg`, `frontend/src/assets/vite.svg` |

---

## 3. Database Migrations Created & Applied

1. `requests.0008_alter_functionrequest_faculty` — Alters `FunctionRequest.faculty` `on_delete` to `PROTECT`.
2. `accounts.0004_alter_user_options_user_user_role_idx_and_more` — Adds `user_role_idx` on `accounts_user(role)` and `user_email_idx` on `accounts_user(email)`.
3. `approvals.0002_approvallog_applog_timestamp_idx` — Adds `applog_timestamp_idx` on `approvals_approvallog(timestamp)`.
4. `requests.0009_functionrequest_req_status_idx_and_more` — Adds `req_status_idx`, `req_start_date_idx`, `req_created_at_idx`, and composite `req_venue_sched_idx` (`venue_id, status, start_date, end_date`).

Verified `backend/db.sqlite3` post-migration: all 46 users, 10 departments, 30 faculty, 10 HODs, and 3 halls intact; `makemigrations --check --dry-run` reports `No changes detected`.

---

## 4. Verification & Test Results

| Check | Result | Scope & Notes |
| :--- | :--- | :--- |
| `manage.py check` | **PASS** | `System check identified no issues (0 silenced)` |
| `manage.py test accounts departments halls requests --verbosity=2` | **41 / 41 PASS** | Ran after final backend edit (`305.669s`). Covers auth/security (`4`), user/data integrity (`6`), halls (`1`), and workflow/permissions/API/notifications/PDF (`30`). |
| `frontend/node_modules/.bin/eslint.cmd .` | **PASS (0 errors, 0 warnings)** | Down from `46 problems (44 errors, 2 warnings)`. |
| `npx vite build` | **PASS (`1.93s`)** | Ran after final frontend edit; zero chunk warnings. |

---

## 5. Before / After Performance & Bundle Benchmarks

### 5.1 Backend API Benchmarks (Measured on Isolated `:memory:` SQLite DB, N = 200 Requests, 42 Users, 5 Halls)

| Endpoint | Before Queries | After Queries | Before Latency | After Latency | Before Payload | After Payload |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `GET /api/v1/requests/` (Mgmt) | **2,602** | **3** (-99.9%) | `4,219.32 ms` | `59.40 ms` (-98.6%) | `419,785 B` | `13,635 B` (page=25) |
| `Dashboard` (`GET /requests/` -> `GET /requests/stats/`) | **2,602** | **2** (-99.9%) | `4,219.32 ms` | `5.33 ms` (-99.9%) | `419,785 B` | `86 B` (-99.98%) |
| `GET /api/v1/requests/?all_approved=true` (33 approved) | **431** | **3** (-99.3%) | `251.30 ms` | `9.91 ms` (-96.1%) | `69,132 B` | `7,428 B` (-89.3%) |
| `GET /api/v1/requests/queue/` (34 pending) | **431** | **3** (-99.3%) | `455.99 ms` | `16.38 ms` (-96.4%) | `69,442 B` | `13,754 B` (-80.2%) |
| `GET /api/v1/users/` (42 users) | **84** | **3** (-96.4%) | `28.70 ms` | `9.40 ms` (-67.2%) | `6,101 B` | `4,159 B` (-31.8%) |
| `GET /api/v1/halls/available/` | `3` (full-table Python scan) | `3` (SQL index `req_venue_sched_idx`) | `9.50 ms` | `16.95 ms` | `814 B` | `814 B` |

### 5.2 SQLite `EXPLAIN QUERY PLAN` Verification
- Double-booking overlap: `SEARCH requests_functionrequest USING INDEX req_venue_sched_idx (venue_id=? AND status=? AND start_date<?)`
- Queue status filter: `SEARCH requests_functionrequest USING INDEX req_status_idx (status=?)`
- Stats aggregation: `SCAN requests_functionrequest USING COVERING INDEX req_status_idx`
- Role email lookup: `SEARCH accounts_user USING INDEX user_role_idx (role=?)`

### 5.3 Frontend Bundle Comparison (Measured via `npx vite build`)

| Metric | Before | After | Change |
| :--- | :---: | :---: | :---: |
| Entry JS (`index-*.js`) | `664.30 kB` (`191.88 kB` gzip) | `284.97 kB` (`93.60 kB` gzip) | **-57.1% raw / -51.2% gzip** |
| CSS (`index-*.css`) | `18.93 kB` (`4.24 kB` gzip) | `8.73 kB` (`2.28 kB` gzip) | **-53.9% raw** |
| Modules Transformed | `2,222` | `1,850` | **-372 modules** |
| Vite Chunk Warning (`>500 kB`) | Triggered | **None** | Resolved via `React.lazy` + dead dep removal |

---

## 6. Storage Archive Manifest & Verification

- **Archive Location:** `media_archive/2026-12-07_orphaned_iqac_media/`
- **Manifest:** `media_archive/2026-12-07_orphaned_iqac_media/manifest.json`
- **Verified Counts:** `30` files archived, `13,794,745` bytes total (`19` duplicate files accounting for `10,312,102` bytes). All `30` SHA-256 digests matched source files on verification.
- **Original Files Status:** Originals inside `backend/media/` remain **retained** pending explicit deletion approval.

---

## 7. Database Backup & Recovery Procedures

### Neon PostgreSQL (Production)
1. **Manual / Scheduled Backup:**
   ```bash
   pg_dump "$DATABASE_URL" --format=custom --no-owner --no-acl -f "backup_$(date +%F_%H%M).dump"
   ```
2. **Restore:**
   ```bash
   pg_restore --clean --if-exists --no-owner --no-acl -d "$DATABASE_URL" backup_YYYY-MM-DD_HHMM.dump
   ```
3. **Neon Point-in-Time Recovery (PITR):** Use Neon Console **Branches -> Restore from timestamp** to create a recovery branch before destructive operations, verify row counts, then promote.

### Local SQLite (Development)
- Online backup: `sqlite3 backend/db.sqlite3 ".backup 'backups/db.sqlite3.backup_YYYYMMDD'"`
- Restore: Stop Django server and copy the verified backup back to `backend/db.sqlite3`.

---

## 8. Remaining Known Issues & Notes

1. **`render.yaml` Env Config Preserved:** `render.yaml` still specifies `CORS_ALLOW_ALL_ORIGINS: "True"`; update that value to `"False"` and populate `CORS_ALLOWED_ORIGINS` and `ALLOWED_HOSTS` in the Render dashboard before production deploy.
2. **Orphaned Media Originals Retained:** The 30 archived files in `backend/media/` (`13.79 MB`) have not been deleted yet awaiting user confirmation.
3. **Excel Bulk Import Format:** `openpyxl` supports `.xlsx` (modern Excel) only; legacy `.xls` binary files return a clear `400` validation error.
4. **Calendar Page Cap:** `EventTracker.jsx` requests `page_size=200` (the API `max_page_size`); if total active/historical events exceed 200, adding server-side `start_date`/`end_date` month filtering is recommended.
5. **Live Browser E2E Not Run:** Frontend changes were verified via ESLint (`0` errors) and Vite production bundling (`1.93s`), while backend API contracts were verified via Django `TestCase` (`41/41` passed); interactive browser clicking across all screens was not executed automatically.

---

## 9. Deployment & Rollback Instructions

### Deployment
1. Set Render environment variables: `SECRET_KEY` (strong random >= 32 bytes), `DEBUG=False`, `ALLOWED_HOSTS=<render-domain>`, `CORS_ALLOW_ALL_ORIGINS=False`, `CORS_ALLOWED_ORIGINS=https://<vercel-domain>`, `DATABASE_URL=<neon-url>`, and **Brevo HTTPS Email API** (`BREVO_API_KEY`, `BREVO_SENDER_EMAIL`, optional `BREVO_SENDER_NAME`) or SMTP vars (`EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`).
2. Deploy backend (`./backend/build.sh` installs slim `requirements.txt` and runs `collectstatic`; `./backend/start.sh` applies migrations including `requests.0008`/`0009`, `accounts.0004`, `approvals.0002` and starts `gunicorn` with `gthread`).
3. If seeding a brand-new empty database, run `python backend/manage.py seed_data` manually once, then immediately rotate seeded passwords.
4. Deploy `frontend/` to Vercel with `VITE_API_URL=https://<render-domain>/api/v1/`.

### Rollback
1. **Database Migrations:** Before reverting code, roll back migrations in reverse order:
   ```bash
   python backend/manage.py migrate requests 0007
   python backend/manage.py migrate approvals 0001
   python backend/manage.py migrate accounts 0003
   ```
   Or restore `backups/db.sqlite3.backup_20261207` (local) / `pg_restore` (production).
2. **Code:** `git checkout main` (or `git revert` on `opt/audit-remediation` commits) and redeploy Render/Vercel.
