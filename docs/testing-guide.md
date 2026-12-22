# RouteX Testing Guide

This guide documents the tests and checks currently configured in RouteX. It
does not imply that business workflows or external services are covered.
For local environment setup, see [Project Setup](./project-setup.md) and
[Environment Configuration](./environment-configuration.md).

## 1. Testing Strategy and Current Scope

The repository currently has:

- Backend unit tests using Pytest, HTTPX, mocks, and a database dependency override.
- PostgreSQL integration tests against the dedicated `postgres-test` service.
- One frontend Playwright end-to-end test for the verification page.
- CI checks for Python dependencies and compilation, backend unit and
  PostgreSQL integration tests, TypeScript, ESLint, the frontend build, and
  the Playwright test.

Unit tests do not connect to PostgreSQL or Redis. PostgreSQL integration tests
require an explicit `TEST_DATABASE_URL` and verify the database name, test
role, endpoint, and PostgreSQL 18 identity before creating temporary tables.
They do not reset or drop the database. The Playwright test does not require
the backend.

No Celery task tests, security tests, load tests, or business-workflow tests
are currently configured. No coverage tool or coverage percentage is
configured.

The commands below show how to run the currently configured checks.

## 2. Backend Testing with Pytest

From the repository root, set test-only credentials and start only the
dedicated PostgreSQL test service. The existing `db` service and its volume
are not involved:

```powershell
$env:ROUTEX_TEST_DATABASE_USER = 'routex_test_user'
$env:ROUTEX_TEST_DATABASE_PASSWORD = 'replace-with-a-local-test-only-password'
docker compose --profile testing --env-file backend\.env up -d postgres-test
$encodedTestPassword = [Uri]::EscapeDataString($env:ROUTEX_TEST_DATABASE_PASSWORD)
$env:TEST_DATABASE_URL = "postgresql+psycopg://$($env:ROUTEX_TEST_DATABASE_USER):$encodedTestPassword@127.0.0.1:55433/routex_test"

Set-Location backend
.\.venv\Scripts\python.exe -m pytest
```

`TEST_DATABASE_URL` is required for integration tests. The test support code
rejects other database names, roles, hosts, and ports and compares the target
against the application database URL. Keep the URL in the current shell
environment and do not print it.

Run tests by category, all backend tests, or only the Alembic integration check:

```powershell
python -m pytest -m unit
python -m pytest -m integration
python -m pytest
python -m pytest -m postgresql -k alembic
```

Stop only the test service when finished. This preserves its dedicated volume
and leaves the development service and volume untouched:

```powershell
Set-Location ..
docker compose --profile testing --env-file backend\.env stop postgres-test
Remove-Item Env:TEST_DATABASE_URL
Remove-Item Env:ROUTEX_TEST_DATABASE_USER
Remove-Item Env:ROUTEX_TEST_DATABASE_PASSWORD
```

Install the requirements first if needed:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

`backend/pytest.ini` sets `pythonpath = .`, discovers tests in `tests`, and
registers `unit`, `integration`, and `postgresql` markers. Strict marker
checking catches misspelled categories.

## 3. Backend Test Structure and Existing Cases

The current backend test files include:

- `backend/tests/conftest.py` creates the async HTTPX test client and overrides
  the FastAPI database dependency. It also provides verified PostgreSQL engine,
  connection, and session fixtures.
- `backend/tests/test_api.py` tests the root and health endpoints.
- `backend/tests/test_config.py` and `backend/tests/test_db_foundation.py`
  cover centralized settings and the shared SQLAlchemy foundation as unit
  tests.
- `backend/tests/test_postgres_safety.py` checks test URL safety without a
  database connection.
- `backend/tests/test_postgresql_integration.py` tests real PostgreSQL and
  Alembic behavior with temporary objects.

The existing cases assert that:

- `GET /` returns HTTP 200 and the expected welcome message and status.
- `GET /health` returns HTTP 200 and the expected healthy response when the
  overridden database dependency is used.

These are API behavior tests for the current endpoints, not tests of business
domain behavior.

## 4. Database Dependency Overrides and Test Isolation

The API unit-test fixture sets an isolated placeholder application database
configuration and replaces `get_db` with a generator that yields a
`MagicMock` session. The dependency override is removed or restored after each
client fixture, so the health test does not connect to PostgreSQL. Integration
fixtures use only the explicit `TEST_DATABASE_URL`, verify its PostgreSQL
identity, and wrap each test in an outer transaction that is rolled back.

Unit tests do not require PostgreSQL, Redis, Docker Compose, or a development
`.env` file. Integration tests require the dedicated test service and
`TEST_DATABASE_URL`; they do not fall back to application database settings.
The service has a separate volume and host port. Tests do not drop or reset
the database.

## 5. Frontend End-to-End Testing with Playwright

The current E2E test is `frontend/tests/e2e/home.spec.ts`. It visits `/` and
checks that the RouteX heading, product description, frontend-running message,
and React, TypeScript, Vite, and Tailwind CSS labels are visible.

It does not verify a successful API response or a business workflow. The
frontend catches API request errors and renders the page regardless, so this
test can run without the backend or Docker services.

Run it from `frontend`:

```powershell
npm run test:e2e
```

## 6. Browser Installation and Configuration

Install the project's frontend dependencies and the Chromium browser once:

```powershell
Set-Location frontend
npm ci
npx playwright install chromium
```

`frontend/playwright.config.ts` selects the Chromium project, uses
`http://localhost:5173` as its base URL, and starts the Vite development server
with `npm run dev -- --host localhost`. Outside CI, it reuses an existing
server at that URL when available. In CI, it does not reuse an existing
server, forbids focused tests, and configures two retries. Traces are collected
on the first retry.

The GitHub Actions workflow installs Chromium and its system dependencies with
`npx playwright install --with-deps chromium` on Ubuntu.

## 7. TypeScript Checks

From `frontend`, run the TypeScript project build check:

```powershell
npx tsc -b
```

The `build` npm script also runs `tsc -b` before building the Vite bundle.

## 8. ESLint Checks

From `frontend`, run the configured ESLint script:

```powershell
npm run lint
```

This invokes `eslint .` as defined in `frontend/package.json`.

## 9. Frontend Production Build Verification

From `frontend`, run:

```powershell
npm run build
```

The script runs `tsc -b && vite build`. This checks TypeScript as part of the
production bundle build; it does not test backend integration or deployment.

## 10. GitHub Actions CI Pipeline

`.github/workflows/ci.yml` runs on pushes and pull requests targeting `main`.
Both jobs run on `ubuntu-latest`.

The backend job uses Python `3.12` and provisions a separate PostgreSQL 18
`postgres-test` service with a `routex_test` database. It installs
`backend/requirements.txt`, then runs these checks from `backend`:

```text
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip check
python -m compileall -q app migrations tests
python -m pytest -m unit
python -m pytest -m integration
python -m pytest
```

The frontend job uses Node.js `22` and runs these install and check commands
from `frontend`:

```text
npm ci
npx tsc -b
npm run lint
npm run build
npx playwright install --with-deps chromium
npm run test:e2e
```

The workflow sets `CI=true` for the Playwright test step. PostgreSQL is
provisioned only for backend integration tests; Redis is not started.

## 11. Running All Available Checks Locally

Run the backend checks from `backend`:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m compileall -q app migrations tests
.\.venv\Scripts\python.exe -m pytest
```

Run the frontend checks from `frontend`:

```powershell
Set-Location frontend
npm ci
npx tsc -b
npm run lint
npm run build
npx playwright install chromium
npm run test:e2e
```

Install Playwright Chromium once per required browser installation; it need not
be reinstalled for every test run. The local browser command does not use
`--with-deps`, which is the CI-specific Ubuntu command.

## 12. Understanding Results and Common Failures

- **Pytest cannot import the application:** Run it from `backend`, use the
  backend virtual environment, and install `requirements.txt`. The configured
  `pythonpath = .` assumes that working directory.
- **PostgreSQL integration tests cannot connect:** Start only `postgres-test`,
  check its health with `docker compose --env-file backend\.env ps
  postgres-test`, and verify that `TEST_DATABASE_URL` targets
  `127.0.0.1:55433/routex_test`. Do not redirect it to the development DB.
- **A unit test appears to need PostgreSQL:** Unit tests use a dependency
  override or local SQLAlchemy objects. Only tests marked `integration` and
  `postgresql` require the test service.
- **Playwright cannot launch Chromium:** Run `npx playwright install chromium`
  from `frontend`. On the Ubuntu CI runner, the workflow uses
  `--with-deps`.
- **Playwright visits an unexpected page locally:** The config reuses an
  existing server at `http://localhost:5173` outside CI. Stop or verify that
  server before rerunning the test.
- **The frontend displays an API error during E2E:** The current E2E test
  checks the verification page, not backend connectivity. Start the API only
  when manually checking the API status display.
- **TypeScript, lint, or build checks fail:** Run the failing command from
  `frontend` and address the reported diagnostics before rerunning the checks.

## 13. Current Testing Limitations and Future Recommendations

Current automated coverage includes PostgreSQL connection and session
behavior, transactions, UUIDs, UTC timestamps, constraints, indexes, and a
temporary Alembic upgrade/downgrade check. There are no tests for business
routes, Celery task execution, Redis failure handling, authentication,
security, performance, or end-to-end business workflows.

As functionality is added, continue adding focused tests alongside it:

- Backend route and validation tests, including error cases.
- Business database integration tests against the isolated test service.
- Reviewed Alembic revision checks when business models and migrations are
  introduced.
- Celery task tests and broker/result-backend integration checks.
- Frontend tests for API success/error states and user workflows.
- Broader Playwright flows only after those workflows exist.

These are recommendations, not tests currently present in the repository.
