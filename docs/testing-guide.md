# RouteX Testing Guide

This guide documents the tests and checks currently configured in RouteX. It
does not imply that business workflows or external services are covered.
For local environment setup, see [Project Setup](./project-setup.md) and
[Environment Configuration](./environment-configuration.md).

## 1. Testing Strategy and Current Scope

The repository currently has:

- Backend API tests using Pytest, HTTPX, and a database dependency override.
- One frontend Playwright end-to-end test for the verification page.
- CI checks for Python dependencies and compilation, Pytest, TypeScript,
  ESLint, the frontend build, and the Playwright test.

The backend tests do not connect to PostgreSQL or Redis. The Playwright test
does not require the backend. Compose is not used to run either automated test
suite.

No integration tests against a real database, Celery task tests, security
tests, load tests, or business-workflow tests are currently configured. No
coverage tool or coverage percentage is configured.

The commands below describe available checks; they were inspected for this
guide and were not executed as part of creating it.

## 2. Backend Testing with Pytest

From the repository root, run the backend tests from `backend`:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pytest
```

Install the requirements first if needed:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

`backend/pytest.ini` sets `pythonpath = .`, discovers tests in `tests`, matches
files named `test_*.py`, and adds `-ra` to the Pytest options.

## 3. Backend Test Structure and Existing Cases

The current backend test files are:

- `backend/tests/conftest.py` creates the async HTTPX test client and overrides
  the FastAPI database dependency.
- `backend/tests/test_api.py` tests the root and health endpoints.

The existing cases assert that:

- `GET /` returns HTTP 200 and the expected welcome message and status.
- `GET /health` returns HTTP 200 and the expected healthy response when the
  overridden database dependency is used.

These are API behavior tests for the current endpoints, not tests of business
domain behavior.

## 4. Database Dependency Overrides and Test Isolation

The test fixture sets database environment variables to a test-named target
and replaces `get_db` with a generator that yields a `MagicMock` session.
FastAPI's dependency override is removed or restored after each client
fixture. The health test therefore exercises the route through a fake session,
not a live PostgreSQL connection.

The backend Pytest suite does not require PostgreSQL, Redis, Docker Compose, or
a development `.env` file. The fixture supplies the required database
environment values before importing the application. Keep any future
database integration tests pointed at a separately provisioned test database;
do not use development or production data.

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

The backend job uses Python `3.12`, installs `backend/requirements.txt`, then
runs these installation and check commands from `backend`:

```text
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip check
python -m compileall -q app migrations tests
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

The workflow sets `CI=true` for the Playwright test step. It does not start
PostgreSQL or Redis; the current automated tests do not require them.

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
- **A backend test appears to need PostgreSQL:** The current fixture overrides
  `get_db` and uses a fake session. A test that connects to a real database
  would be a new integration test and should use an isolated test database.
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

Current automated coverage is limited to the two backend endpoint cases and
the frontend verification-page test described above. There are no tests for
business routes, SQLAlchemy models, migrations, live PostgreSQL behavior,
Celery task execution, Redis failure handling, authentication, security,
performance, or end-to-end business workflows.

As functionality is added, consider adding focused tests alongside it:

- Backend route and validation tests, including error cases.
- Database integration tests against a dedicated test database, with explicit
  setup and cleanup.
- Alembic revision checks when migrations and models are introduced.
- Celery task tests and broker/result-backend integration checks.
- Frontend tests for API success/error states and user workflows.
- Broader Playwright flows only after those workflows exist.

These are recommendations, not tests currently present in the repository.
