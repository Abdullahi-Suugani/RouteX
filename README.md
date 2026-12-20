# RouteX

RouteX is a logistics and fleet management system designed to manage shipment registration, package tracking, warehouse operations, fleet management, dispatch, deliveries, and financial records.

## Project Architecture

RouteX uses a modular monolith architecture with separate frontend and backend deployments.

## Technology Stack

### Frontend
- React
- TypeScript
- Tailwind CSS

### Backend
- Python
- FastAPI
- SQLAlchemy
- Alembic

### Database and Background Processing
- PostgreSQL
- Redis
- Celery

### Infrastructure and Testing
- Docker
- GitHub Actions
- Pytest
- Playwright

## Project Structure

- `frontend/` Frontend application
- `backend/` Backend application
- `infrastructure/` Infrastructure configuration
- `docs/` Project documentation
- `scripts/` Development and maintenance scripts
- `.github/workflows/` CI workflows

## Version 1 Scope

RouteX V1 focuses on logistics operations in Mogadishu, Somalia.

AI features, SMS notifications, international shipping, and external payment gateways are excluded from V1.

## Project Status

Development environment setup.

## Local Docker Development

Start Docker Desktop with Linux containers enabled, then run this command from the
repository root:

```powershell
docker compose --env-file backend/.env up --build
```

Compose reads database credentials from the existing `backend/.env`; it does not
include that file in the backend image. If the file is missing, copy
`backend/.env.example` to `backend/.env` and set a local development password
before starting Compose.

The containers use PostgreSQL on host port `55432`, Redis on `56379`, and the API
on `8001` by default, keeping the local PostgreSQL and backend ports available.
Override these with `ROUTEX_POSTGRES_PORT`, `ROUTEX_REDIS_PORT`, or
`ROUTEX_API_PORT` if needed. To use the Docker API from the locally run frontend,
set `VITE_API_BASE_URL=http://127.0.0.1:8001` in the ignored `frontend/.env`;
the normal local backend workflow remains on port `8000`.

Stop the services with `docker compose --env-file backend/.env down`. Named
volumes preserve PostgreSQL and Redis data; do not add `-v` if you want to keep
that data.

The `worker` service starts with the stack and waits for Redis to become healthy.
Check service health with:

```powershell
docker compose --env-file backend/.env ps
```

Submit the sample task from the API container and wait for its result:

```powershell
docker compose --env-file backend/.env exec -T api python -c "from app.tasks import add; result = add.delay(20, 22); print(result.get(timeout=30))"
```

The expected output is `42`. Celery broker and result-backend URLs are provided
through environment variables; Compose uses the `redis` service hostname for
container-to-container connections.

## Testing

Install backend dependencies if needed, then run endpoint tests from the backend
directory:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest
```

The test fixtures override the database dependency and set a separate,
non-development test database target. The tests do not connect to or write to
the configured development database. Any future database integration tests
should use a separately provisioned test database.

Install Playwright's Chromium browser once, then run the frontend end-to-end
test from the frontend directory:

```powershell
Set-Location frontend
npm ci
npx playwright install chromium
npm run test:e2e
```

Playwright reuses an existing local Vite server when available and starts one
otherwise. The browser test checks the RouteX page without requiring a running
backend.

## License

All rights reserved.
