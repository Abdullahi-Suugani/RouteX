# RouteX GitHub Actions and CI Guide

This guide describes the GitHub Actions workflow currently configured for
RouteX. CI checks selected backend and frontend code quality and tests; it does
not deploy the application or verify production readiness.

For local test commands, see [Testing Guide](./testing-guide.md). For
development workflows, see [Development Guide](./development-guide.md).

## 1. Introduction to CI

Continuous integration runs the configured checks automatically for changes
targeting `main`. The current workflow is a single workflow named `CI` with
separate backend and frontend jobs. A workflow run reports the result of those
configured steps; it is not evidence that every branch, environment, or
business workflow has been tested.

## 2. GitHub Actions Workflow Structure

The workflow is defined in `.github/workflows/ci.yml`. It defines:

- `backend`, displayed as **Backend checks**.
- `frontend`, displayed as **Frontend checks**.

Both jobs run on `ubuntu-latest`. They are separate jobs and do not start
PostgreSQL or Redis service containers. The frontend job does not depend on
the backend job.

## 3. Workflow Triggers

The `CI` workflow runs on:

- `push` events to `main`.
- `pull_request` events targeting `main`.

No other branch filters, path filters, schedule, or manual
`workflow_dispatch` trigger is configured. The workflow does not claim that a
run has passed until a corresponding GitHub Actions result is available.

## 4. Permissions and Concurrency

The workflow sets `permissions: contents: read`. Its concurrency group uses
the workflow name and Git ref:

```yaml
group: ci-${{ github.workflow }}-${{ github.ref }}
cancel-in-progress: true
```

For a matching group, a newer run cancels an in-progress run. This reduces
duplicate work for updates to the same ref; a canceled run is not a passing
result.

## 5. Backend CI Job

The `backend` job runs in the `backend` working directory. It uses Python
`3.12`, configured with `actions/setup-python@v5`, and caches pip using
`backend/requirements.txt` as its dependency file.

Its steps are:

1. Check out the repository with `actions/checkout@v4`.
2. Set up Python `3.12`.
3. Upgrade pip and install `requirements.txt`:

   ```text
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt
   ```

4. Validate installed dependency compatibility:

   ```text
   python -m pip check
   ```

5. Compile backend application, migration, and test Python files:

   ```text
   python -m compileall -q app migrations tests
   ```

6. Run Pytest:

   ```text
   python -m pytest
   ```

The current backend tests cover the root and health endpoints. Their fixture
sets test database environment values and overrides the FastAPI database
dependency with a fake session. The tests do not connect to PostgreSQL or
Redis. The workflow does not provision either service.

## 6. Frontend CI Job

The `frontend` job runs in the `frontend` working directory. It uses Node.js
`22`, configured with `actions/setup-node@v4`, and caches npm using
`frontend/package-lock.json`.

Its steps are:

1. Check out the repository with `actions/checkout@v4`.
2. Set up Node.js `22`.
3. Install dependencies exactly from the lockfile:

   ```text
   npm ci
   ```

4. Check TypeScript:

   ```text
   npx tsc -b
   ```

5. Run ESLint:

   ```text
   npm run lint
   ```

6. Build the frontend:

   ```text
   npm run build
   ```

   This script runs `tsc -b && vite build`.

7. Install Chromium and its Linux dependencies:

   ```text
   npx playwright install --with-deps chromium
   ```

8. Run the E2E test:

   ```text
   npm run test:e2e
   ```

The current Playwright test checks that the RouteX verification page renders.
It does not require the backend or test a successful API response or business
workflow. In CI, `CI=true` makes Playwright avoid reusing an existing Vite
server, forbid focused tests, and configure two retries.

## 7. CI Environment Variables and Placeholders

The backend job sets:

```text
DATABASE_PASSWORD=ci-placeholder
```

This is a non-production placeholder for CI, not a credential. The backend
test fixture also sets test database values before importing the application
and overrides the database dependency. No real database connection is made.

The Playwright step sets `CI=true`. The workflow does not configure real
database credentials, Redis URLs, Compose services, or a frontend API base URL.

## 8. Viewing Workflow Runs and Job Logs

In the GitHub repository:

1. Open the **Actions** tab.
2. Select the **CI** workflow.
3. Choose a run associated with the relevant push or pull request.
4. Open **Backend checks** or **Frontend checks**, then select a step to view
   its logs.

The workflow page is available at
[github.com/Abdullahi-Suugani/RouteX/actions](https://github.com/Abdullahi-Suugani/RouteX/actions).
A green check indicates that the configured jobs succeeded; it does not imply
coverage of checks that the workflow does not contain.

## 9. Diagnosing Common CI Failures

- **Dependency installation or `pip check` fails:** Review the backend
  requirements and the installation/check output in the backend job.
- **Python compilation or Pytest fails:** Use the failing step's traceback or
  assertion output. The current backend tests use a dependency override; they
  do not test a live PostgreSQL or Redis service.
- **`npm ci` fails:** Check that `frontend/package-lock.json` is consistent
  with `frontend/package.json` and that the npm registry dependencies resolve.
- **TypeScript, ESLint, or build fails:** Run the corresponding command from
  `frontend` locally and inspect the reported diagnostics.
- **Playwright installation or tests fail:** Review the Chromium installation
  output and Playwright step logs. The CI runner is Ubuntu and installs browser
  system dependencies with `--with-deps`.
- **Playwright cannot reach its Vite server:** The configuration starts
  `npm run dev -- --host localhost` at `http://localhost:5173` with a
  120-second startup timeout. In CI it does not reuse an existing server.

These are troubleshooting suggestions, not claims about current or previous
workflow failures.

## 10. Preparing Changes Before Opening a Pull Request

Before opening a pull request targeting `main`, run the available checks
locally. From `backend`:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m compileall -q app migrations tests
.\.venv\Scripts\python.exe -m pytest
```

From `frontend`:

```powershell
npm ci
npx tsc -b
npm run lint
npm run build
npx playwright install chromium
npm run test:e2e
```

Local success is useful feedback but is not a GitHub Actions result. Confirm
that the CI run for the pull request has completed and review any failed or
canceled steps. See [Testing Guide](./testing-guide.md) for what the current
tests cover.

## 11. Current CI Limitations and Future Improvements

The current workflow:

- Runs only on Ubuntu, with one Python and one Node.js version; it has no OS or
  version matrix.
- Does not start PostgreSQL or Redis, run `docker compose`, build the backend
  Docker image, or test persistent volumes.
- Does not run a dedicated Python linter or formatter.
- Uses mocked database access in backend tests and has no live database or
  Celery integration tests.
- Runs one frontend E2E smoke test for the verification page.
- Does not configure coverage collection, security scanning, load testing,
  deployment, or release automation.
- Has no separate manual or scheduled workflow trigger.

Possible future additions include isolated database integration jobs,
dedicated Celery tests, broader frontend workflows, coverage reporting,
container build checks, and additional version/platform jobs. These are
recommendations only; they are not current workflow capabilities.

The workflow's current result was not checked while preparing this guide.
