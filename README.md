# RouteX

RouteX is a logistics and fleet management project intended to support
operations in Mogadishu, Somalia. Its planned users include logistics and
fleet teams coordinating shipments, warehouses, dispatch, deliveries, and
financial records. **RouteX is currently at the foundation stage:** those
business workflows are not implemented.

## Current Implementation Status

The repository currently provides a development foundation, not a complete
logistics product or production-ready service:

- A React frontend verification screen that requests the API root endpoint.
- A FastAPI backend with `GET /` and `GET /health`.
- SQLAlchemy database connectivity support and Alembic configuration, but no
  business database tables or migration revisions.
- PostgreSQL and Redis development services, plus a Celery worker with one
  sample addition task.

Shipment registration, package tracking, customer management, warehouse
operations, fleet operations, dispatch, delivery, finance, and authentication
features are not currently implemented.

## Architecture

The intended architecture is a **modular monolith**: business capabilities
will be organized into modules within the backend and frontend applications,
rather than deployed as separate business microservices. The frontend and
backend are separate applications. The current runtime foundation consists of
the frontend plus a Docker Compose stack for the API, PostgreSQL, Redis, and
Celery worker; the frontend runs separately with Vite.

## Technology Stack

- **Frontend:** React, TypeScript, Vite, Tailwind CSS; Node.js 22 for local
  setup and CI (the setup guide specifies Node.js 22.13 or later in the 22.x
  line).
- **Backend:** FastAPI, SQLAlchemy, Alembic; Python 3.12 for documented local
  setup and CI. The backend Docker image uses Python 3.14. The repository
  does not declare a formal Python compatibility range.
- **Data and background processing:** PostgreSQL 18, Redis 7, Celery
- **Development and quality checks:** Docker Compose, Pytest, Playwright,
  GitHub Actions

## Repository Structure

```text
RouteX/
├── backend/
│   ├── app/              # FastAPI app, configuration, database, sample task
│   ├── migrations/       # Alembic setup; no revision files yet
│   └── tests/            # Backend API tests
├── frontend/
│   ├── src/              # React app and API helper
│   └── tests/e2e/        # Playwright end-to-end test
├── docs/
│   ├── project-setup.md
│   ├── environment-configuration.md
│   ├── development-guide.md
│   ├── testing-guide.md
│   ├── infrastructure-guide.md
│   └── ci-guide.md
├── .github/workflows/    # GitHub Actions CI
└── compose.yaml          # Local API, PostgreSQL, Redis, and worker services
```

## Local Development Quick Start

The commands below assume Windows PowerShell, Docker Desktop with Linux
containers, and a checkout at the repository root. For prerequisites, local
backend alternatives, environment details, and troubleshooting, see the
[Project Setup Guide](docs/project-setup.md).

1. Create local environment files:

   ```powershell
   Copy-Item backend\.env.example backend\.env
   Copy-Item frontend\.env.example frontend\.env
   ```

   Set a local, non-empty `DATABASE_PASSWORD` in `backend\.env`. In
   `frontend\.env`, set `VITE_API_BASE_URL=http://127.0.0.1:8001` to use the
   Compose API. Do not commit environment files or put secrets in `VITE_*`
   variables.

2. Start the backend services from the repository root:

   ```powershell
   docker compose --env-file backend\.env up --build -d
   ```

   Compose starts `api`, `db` (PostgreSQL), `redis`, and `worker`. Default
   Windows host ports are API `8001`, PostgreSQL `55432`, and Redis `56379`;
   PostgreSQL and Redis listen on container ports `5432` and `6379`.

3. In a separate PowerShell terminal, install and start the frontend:

   ```powershell
   Set-Location frontend
   npm ci
   npm run dev -- --host 127.0.0.1
   ```

   Open `http://127.0.0.1:5173`.

Stop the Compose services while preserving their named data volumes with
`docker compose --env-file backend\.env down`. Do not add `-v` unless you
intend to delete those volumes.

## API Health

The API is available at `http://127.0.0.1:8001` when using the default Compose
configuration. Check database connectivity with:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8001/health"
```

The `/health` endpoint runs a database connectivity query. It does not confirm
that business tables or migrations exist. See the [Environment Configuration
Guide](docs/environment-configuration.md) for host and container addresses.

## Testing and CI

Backend tests use Pytest and a database dependency override; they do not
require a live PostgreSQL or Redis service. The current Playwright test checks
the frontend verification page and does not require the backend. GitHub
Actions runs separate backend and frontend jobs on pushes and pull requests
targeting `main`; CI uses Python 3.12 and Node.js 22. These checks do not
cover business workflows or demonstrate production readiness. See the
[Testing Guide](docs/testing-guide.md) and [CI Guide](docs/ci-guide.md).

## Documentation

- [Project setup](docs/project-setup.md) — prerequisites and first-time setup
- [Environment configuration](docs/environment-configuration.md) — variables,
  `.env` loading, ports, and safe configuration
- [Development guide](docs/development-guide.md) — architecture and daily
  backend/frontend workflows
- [Testing guide](docs/testing-guide.md) — current tests and local checks
- [Infrastructure guide](docs/infrastructure-guide.md) — Compose services,
  networking, health checks, and volumes
- [CI guide](docs/ci-guide.md) — GitHub Actions jobs and limitations

## Scope and Limitations

Version 1 is planned around logistics operations in Mogadishu, Somalia. AI
features, SMS notifications, international shipping, and external payment
gateways are outside the stated V1 scope. The current implementation remains a
foundation: its business modules, business API routes, and business database
schema have not yet been built. The existing `GET /` and `GET /health`
endpoints are foundation endpoints, not business API routes. Local Compose
configuration is for development and does not provide production deployment,
backups, or production hardening.

## Contributing

Keep changes focused, distinguish implemented behavior from planned features,
and add or update tests when introducing functionality. Run the relevant
backend and frontend checks and review `git diff` before proposing changes.
Never commit credentials or local environment files. Follow the detailed
[Development Guide](docs/development-guide.md) and [Testing
Guide](docs/testing-guide.md) for repository workflows.

## License

All rights reserved.
