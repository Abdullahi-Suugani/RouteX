# RouteX Development Guide

This guide describes daily development against the current RouteX codebase.
RouteX is still in development; the architecture and directory names include
places for future modules, but most business functionality has not been
implemented.

For first-time machine setup, see [Project Setup](./project-setup.md). For
environment variables, ports, and `.env` behavior, see
[Environment Configuration](./environment-configuration.md).

## 1. Development Workflow Overview

A typical development loop is:

1. Start from an up-to-date working branch and check `git status`.
2. Run the backend and frontend workflows described below.
3. Make a focused change in the appropriate application.
4. Add or update tests for behavior that exists or is being introduced.
5. Run the relevant backend or frontend checks before reviewing the diff.
6. Commit only the intended files.

The backend and frontend are separate applications. They can be run directly
on the development machine or together with the backend services in Docker
Compose. The setup guide covers these choices and the required environment
files.

## 2. Project Architecture

The project describes itself as a modular monolith with separate frontend and
backend applications. The current top-level layout is:

```text
RouteX/
  backend/       FastAPI, SQLAlchemy, Celery, Alembic, and Pytest
  frontend/      React, TypeScript, Vite, and Playwright
  docs/          Project documentation
  infrastructure/docker/  Empty directory
  scripts/       Empty directory
  compose.yaml   Local PostgreSQL, Redis, API, and worker services
  .github/       CI workflow
```

The backend's active FastAPI application is `backend/app/main.py`; the Docker
image starts it as `app.main:app`. The backend also has `core/`, `db/`,
`models/`, `schemas/`, `services/`, and `api/` directories. At present, only
the configuration/database support and the small application entry point and
task are implemented; the business-module directories do not contain business
features or API routers.

The frontend is a separate Vite application. Its current screen is in
`frontend/src/App.tsx`, with its React entry point in `frontend/src/main.tsx`
and its API helper in `frontend/src/lib/api.ts`. There is not currently a
separate components or business-features module.

When adding functionality, keep the modular monolith boundary: implement
backend HTTP routes, schemas, models, and business logic in the backend, and
frontend UI and API calls in the frontend. Do not treat planned logistics
domains as existing modules.

## 3. Backend Development with FastAPI

`backend/app/main.py` creates the FastAPI application and defines the current
routes directly. There are no `APIRouter` modules included today.

Run the API from the `backend` directory with the project's virtual
environment:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

The backend configuration is in `backend/app/core/config.py`. Pydantic
Settings reads `.env` relative to the process working directory, so run local
backend commands from `backend` to load `backend/.env`. Database engine and
session setup live in `backend/app/db/session.py`.

For a future route, a reasonable extension is to add an `APIRouter` module
under `backend/app/api/` and register it from `backend/app/main.py`. Put request
and response types in `backend/app/schemas/`, database models in
`backend/app/models/`, and reusable domain operations in
`backend/app/services/` as those modules are introduced. These directories are
currently scaffolding, not existing business implementations.

## 4. Frontend Development with React, TypeScript, and Vite

The frontend source is under `frontend/src/`. `App.tsx` currently renders the
RouteX verification screen, and `main.tsx` mounts it into the page. The
development server is started by the `dev` script in `frontend/package.json`:

```powershell
Set-Location frontend
npm run dev
```

Vite serves on port `5173` by default. The project also provides `build`,
`lint`, `preview`, and `test:e2e` npm scripts. Use the existing
`frontend/src/lib/api.ts` helper for API requests rather than assuming
business-specific frontend services already exist.

To add frontend functionality, create components or feature folders as needed
and keep HTTP details behind the API helper where appropriate. No separate
component library or frontend domain modules are present now.

## 5. Backend and Frontend Communication

The frontend's `apiRequest` helper reads `VITE_API_BASE_URL`, trims trailing
slashes, and sends requests to that base URL. It expects JSON responses and
wraps network, response, and HTTP errors in `ApiError`.

The current `App.tsx` makes one request to `GET /` and displays the returned
message and status, or an error if it cannot reach the API. It does not call
business endpoints. Successful non-204 responses are parsed as JSON. The API's
CORS configuration currently allows
`http://localhost:5173` and `http://127.0.0.1:5173`.

For direct local processes, the API normally listens on port `8000`; when the
API runs in Compose, the default host port is `8001`. Set
`VITE_API_BASE_URL` to the matching URL in `frontend/.env`. The Compose API
uses the `db` and `redis` service names inside the container network; host
processes use the mapped host ports. See
[Environment Configuration](./environment-configuration.md) for the exact
values and loading behavior.

## 6. API Endpoints Currently Implemented

The current FastAPI application defines only these routes:

| Method | Path | Behavior |
|---|---|---|
| `GET` | `/` | Returns a welcome message and `running` status. |
| `GET` | `/health` | Runs `SELECT 1` through the database dependency and returns service/database health; returns HTTP 503 if a SQLAlchemy database error occurs. |

There are no implemented shipment, package, warehouse, delivery, fleet,
finance, authentication, or other business API routes.

## 7. Database Access with SQLAlchemy

`backend/app/db/base.py` defines the single SQLAlchemy 2.x `DeclarativeBase`,
the shared metadata naming convention, and reusable UUID and timestamp mixins.
Future model modules should be imported by `backend/app/models/__init__.py` so
their tables are registered on this same metadata before Alembic inspects it.
Business models are not present yet.

The `UUIDPrimaryKeyMixin` uses SQLAlchemy's application-side `uuid4` default.
The `TimestampMixin` supplies non-null `created_at` and `updated_at` columns
with timezone-aware types and UTC application defaults. `updated_at` receives
the same UTC default on updates. Use these conventions for mutable records;
records with different approved lifecycle needs should define timestamps
explicitly rather than adding unrelated fields.

`backend/app/db/session.py` builds a `postgresql+psycopg` URL from centralized
Pydantic settings and creates the SQLAlchemy engine and `SessionLocal`. The
engine checks pooled connections before use and reads its pool size, overflow,
timeout, and recycle values from `DATABASE_POOL_SIZE`,
`DATABASE_MAX_OVERFLOW`, `DATABASE_POOL_TIMEOUT_SECONDS`, and
`DATABASE_POOL_RECYCLE_SECONDS`. Their development defaults are 5, 10, 30
seconds, and 1800 seconds.

FastAPI handlers that need database access should use `get_db`, which creates
one session per dependency use and always closes it. If request work raises an
exception, the dependency rolls the session back and re-raises the exception.
It does not commit on success. Future service methods own transaction
boundaries: commit a complete successful business operation explicitly, and
roll back on failure. Related writes such as the approved shipment and invoice
creation must use one service-owned transaction.

The current `/health` route uses this dependency for a connectivity query.
There are no business SQLAlchemy model or table definitions in the repository.
The `backend/app/models/` package is empty apart from its package initializer.
This guide does not inspect the contents of any existing local database
volume.

Keep local and test database targets separate. The existing API tests override
the database dependency with a fake session; they do not exercise a live
database.

## 8. Alembic Migration Workflow

Alembic is installed and configured: `backend/alembic.ini` points to
`backend/migrations/`, and `backend/migrations/env.py` uses
`Base.metadata`. However, `backend/migrations/versions/` currently contains no
revision files, and no business models are registered. There are no business
schema revisions in the repository to apply.

For future schema work:

1. Add SQLAlchemy models using the shared base and conventions in
   `app.db.base`, then import each model module from `app.models` so Alembic
   can see its tables in the shared `Base.metadata`.
2. From `backend`, with the virtual environment and intended development
   database configuration available, generate a candidate revision:

   ```powershell
   .\.venv\Scripts\python.exe -m alembic revision --autogenerate -m "describe schema change"
   ```

3. Review the generated revision carefully; autogeneration is not a substitute
   for reviewing schema changes.
4. After the revision is reviewed and committed, apply it only to the intended
   database:

   ```powershell
   .\.venv\Scripts\python.exe -m alembic upgrade head
   ```

These are future workflow commands, not a setup step for the current empty
migration history. `upgrade` changes the target database schema.

## 9. Background Tasks with Celery and Redis

`backend/app/core/celery_app.py` creates the Celery application from the shared
Pydantic Settings instance in `backend/app/core/config.py`. Both
`CELERY_BROKER_URL` and `CELERY_RESULT_BACKEND` are required when Celery starts.
The API can still import without Celery URLs because those settings are only
required by the worker application.

Compose starts the `worker` service and gives it Redis URLs using the internal
hostname `redis` and port `6379`, together with the database settings required
by future database-backed tasks. A local Celery process loads the same values
from `backend/.env` when started in the backend directory. Refer to
[Environment Configuration](./environment-configuration.md) for safe local
PowerShell examples.

The only current task is `add` in `backend/app/tasks.py`; it returns the sum of
two integers. This guide documents an optional end-to-end task check from the
API container:

```powershell
docker compose --env-file backend\.env exec -T api python -c "from app.tasks import add; result = add.delay(20, 22); print(result.get(timeout=30))"
```

With the Compose worker and Redis available, the expected result is `42`.
This is a sample task check, not an implemented logistics workflow.

## 10. Testing Workflow

### Backend tests

From `backend`, run:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

`backend/tests/test_api.py` covers the root and health endpoints.
`backend/tests/conftest.py` sets a test database target and overrides
`get_db` with a fake session. These tests do not connect to or write to the
development database.

### Frontend end-to-end test

From `frontend`, install Playwright's Chromium browser once and run the test:

```powershell
npm ci
npx playwright install chromium
npm run test:e2e
```

The single current E2E test checks the frontend verification page.
`playwright.config.ts` starts a Vite server when needed and reuses an existing
server outside CI. This test does not require the backend.

## 11. Code Quality and Formatting

The repository does not configure a Python formatter or backend linter such as
Black or Ruff. Backend CI currently runs these checks from `backend`:

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m compileall -q app migrations tests
.\.venv\Scripts\python.exe -m pytest
```

Frontend scripts and CI checks are run from `frontend`:

```powershell
npx tsc -b
npm run lint
npm run build
```

`npm run lint` invokes ESLint. No separate formatting script is configured in
`frontend/package.json`.

## 12. Debugging Common Problems

- **Backend settings fail to load:** Run from `backend` and check that
  `backend/.env` exists and has a non-empty `DATABASE_PASSWORD`. Pydantic
  resolves its `.env` path relative to the current working directory.
- **Database connection fails:** Confirm the database service is running and
  the host/port match where the backend runs. Compose containers use `db:5432`;
  a Windows process connecting to Compose PostgreSQL uses
  `localhost:55432` by default.
- **Celery fails during startup:** Ensure both Celery URLs exist in
  `backend/.env` or the worker environment. The shared settings module validates
  them when Celery starts. In Compose, check the `worker` and `redis` services.
- **Frontend reports a network/configuration error:** Check
  `VITE_API_BASE_URL`, ensure it points to the host API port (`8000` locally,
  `8001` for the Compose API), and restart Vite after editing
  `frontend/.env`. The API allows the configured `localhost` and
  `127.0.0.1` origins on port `5173`.
- **Docker Compose cannot interpolate database values:** From the repository
  root, pass `--env-file backend\.env` and ensure the database name, user, and
  non-empty password are configured.
- **Migration command finds no revisions:** This is the current state; no
  revision files or business models exist yet. Do not treat connectivity
  health as evidence of a created schema.

For first-time installation, port mappings, and environment-file examples,
see [Project Setup](./project-setup.md) and
[Environment Configuration](./environment-configuration.md).

## 13. Git Workflow and Safe Development

- Check `git status` before and after a change, and review `git diff` before
  committing.
- Keep changes focused and run the relevant tests and checks.
- `.gitignore` excludes `.env` and `.env.*` while allowing `.env.example`.
  Never add local credentials to source control; ignore rules do not untrack a
  file that was committed previously.
- Avoid destructive Git operations and avoid deleting Docker volumes as part
  of routine development. Compose's named PostgreSQL and Redis volumes
  preserve local data; do not use `docker compose down -v` unless deletion is
  intentional.
- No branch naming or pull-request convention is specified in the repository;
  follow the current team convention.

## 14. Current Implementation Boundaries

The current implementation is a development scaffold, not a complete
logistics product:

- The backend exposes only `GET /` and `GET /health`.
- The frontend is a verification screen that calls the API root endpoint.
- Celery has one sample addition task.
- Database session infrastructure and Alembic configuration exist, but there
  are no business model/table definitions or migration revisions in the
  repository. Existing local database volume contents are not inferred from
  this source-code state.
- The `api`, `models`, `schemas`, and `services` backend directories do not
  currently contain business route or domain modules.
- No shipment registration, package tracking, warehouse operations, fleet
  management, dispatch, delivery, financial-record, or authentication
  workflows are implemented.

Future contributors can build these modules within the existing frontend and
backend applications while preserving the modular monolith design. Treat them
as new work, not as existing project capabilities.
