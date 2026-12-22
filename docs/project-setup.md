# RouteX Project Setup

This guide covers a first-time development setup on Windows 10 or Windows 11.
RouteX is under development; these instructions are for local development, not
production deployment.

## 1. Project Overview

RouteX is a logistics and fleet management project with a React and TypeScript
frontend and a Python FastAPI backend. PostgreSQL is the configured database,
Redis is configured for Celery background tasks, and Docker Compose runs the
backend services together.

The current backend includes API health and root endpoints and a sample Celery
task. Business database tables and Alembic migration revisions do not
currently exist. A successful health check confirms database connectivity; it
does not mean a business schema has been created.

## 2. System Prerequisites

- **Windows 10 or 11** with PowerShell.
- **Python 3.12** for a locally run backend. CI currently tests Python 3.12.
  The backend Docker image uses Python 3.14; the repository does not declare a
  broader supported Python range.
- **Node.js 22.13 or later in the 22.x line** for the frontend. CI uses Node
  22, and the locked frontend dependencies require a recent Node version.
- **npm**, installed with Node.js. The project uses `npm ci` and its checked-in
  `frontend/package-lock.json`; it does not specify a separate npm version.
- **Docker Desktop** configured to use Linux containers.
- **WSL2**, enabled for Docker Desktop's Linux container workflow.
- **Git** to clone the repository.
- **Visual Studio Code** is recommended for editing and integrated terminals.

Check installed tools in PowerShell:

```powershell
python --version
node --version
npm --version
docker --version
docker compose version
git --version
```

## 3. Clone or Obtain the Repository

If you do not already have the repository, run these commands from the parent
directory where you want the project:

```powershell
git clone https://github.com/Abdullahi-Suugani/RouteX.git
Set-Location RouteX
```

If you already have a checkout, open its root directory in VS Code and use a
terminal at that directory.

## 4. Backend Setup

The backend can run directly on Windows or as the `api` service in Docker
Compose. The Docker route is used in the main workflow below; a local Python
environment is useful for developing or running the backend outside Docker.

To prepare a local backend environment, run from the repository root:

```powershell
Set-Location backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend\.env` and set a non-empty local `DATABASE_PASSWORD`. Keep the
other database values consistent with the PostgreSQL instance you intend to
use. Do not put real credentials in source control.

If PowerShell prevents virtual-environment activation, use the environment's
Python executable directly instead of changing the machine execution policy:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Backend and database addresses

- The Compose API connects to the Compose PostgreSQL service at `db:5432`.
- A backend running directly on Windows connects to the Compose PostgreSQL
  service at `localhost:55432` by default. This is the Windows host mapping
  for the container's port `5432`; it can be overridden with
  `ROUTEX_POSTGRES_PORT`.
- A separately installed PostgreSQL instance may use `localhost:5432`.
- The Compose Redis service is available to Windows processes at
  `localhost:56379` by default. Inside Compose, the service is `redis` on port
  `6379`.

The Compose API and worker receive their container-network settings from
`compose.yaml`. A local Celery worker loads `CELERY_BROKER_URL` and
`CELERY_RESULT_BACKEND` through the shared settings module from `backend/.env`
when started in the backend directory. See [Environment
Configuration](./environment-configuration.md) for the complete behavior and
safe configuration guidance.

To run the API directly on Windows while using the Compose PostgreSQL service,
set `DATABASE_HOST=localhost` and `DATABASE_PORT=55432` in `backend\.env` (or
use the configured `ROUTEX_POSTGRES_PORT`). Then start only PostgreSQL and
Redis from the repository root:

```powershell
docker compose --env-file backend\.env up -d db redis
```

In the backend terminal, run Uvicorn from the `backend` directory:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

The local frontend should then use `http://127.0.0.1:8000`. The main workflow
in this guide instead runs the API and Celery worker in Compose.

## 5. Frontend Setup

Open a second PowerShell terminal at the repository root, then install
frontend dependencies and create its environment file:

```powershell
Set-Location frontend
npm ci
Copy-Item .env.example .env
```

The example frontend URL targets a backend running directly on Windows at
`http://127.0.0.1:8000`. For the Compose API, edit `frontend\.env` and set
`VITE_API_BASE_URL` to `http://127.0.0.1:8001`.

Values with the `VITE_` prefix are public browser configuration. Do not put
secrets in them. Restart the Vite development server after changing the file.

## 6. Docker Desktop Preparation

1. Install and start Docker Desktop.
2. Ensure its Linux container engine is running and WSL2 integration is
   available.
3. From the repository root, confirm the Docker CLI can reach the engine:

   ```powershell
   docker info
   ```

4. Create `backend\.env` if you have not already done so:

   ```powershell
   Copy-Item backend\.env.example backend\.env
   ```

   Set a non-empty local `DATABASE_PASSWORD` in that file before starting
   Compose. Compose uses `--env-file backend\.env` for database-variable
   interpolation, and the API container also receives that file.

## 7. Start PostgreSQL, Redis, API, and Celery

From the repository root, start the Compose services:

```powershell
docker compose --env-file backend\.env up --build -d
```

Compose starts `db` (PostgreSQL), `redis`, `api` (FastAPI), and `worker`
(Celery). The API waits for PostgreSQL and Redis healthchecks; the worker waits
for PostgreSQL and Redis because future tasks may use the database.

Default host ports are:

| Service | Compose service name | Container port | Windows host port |
|---|---|---:|---:|
| PostgreSQL | `db` | `5432` | `55432` |
| Redis | `redis` | `6379` | `56379` |
| FastAPI | `api` | `8000` | `8001` |

PostgreSQL, Redis, and API host ports are bound to `127.0.0.1`. The PostgreSQL,
Redis, and API host ports can be overridden with `ROUTEX_POSTGRES_PORT`,
`ROUTEX_REDIS_PORT`, and `ROUTEX_API_PORT`, respectively.

Check service status and health:

```powershell
docker compose --env-file backend\.env ps
```

To follow service logs:

```powershell
docker compose --env-file backend\.env logs -f api worker db redis
```

## 8. Start the Frontend Development Server

In the frontend terminal, with `frontend\.env` configured for the Compose API:

```powershell
npm run dev -- --host 127.0.0.1
```

Vite serves the development app at `http://127.0.0.1:5173` by default. Leave
this terminal running.

## 9. Verify the Application

Run these checks from a PowerShell terminal at the repository root. Every
Compose command includes the backend env file.

### API health

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8001/"
Invoke-RestMethod -Uri "http://127.0.0.1:8001/health"
```

The `/health` endpoint executes a database query and reports whether the
configured database is connected. For an API running directly on Windows, use
port `8000` instead.

### PostgreSQL connectivity

Check the Compose database readiness:

```powershell
docker compose --env-file backend\.env exec db pg_isready
```

The API `/health` check also verifies that the API can query its configured
database using its configured credentials.

### Redis connectivity

```powershell
docker compose --env-file backend\.env exec redis redis-cli ping
```

The expected Redis response is `PONG`.

### Celery worker connectivity

```powershell
docker compose --env-file backend\.env exec -T worker celery `
  -A app.core.celery_app:celery_app inspect ping --timeout=5
```

The worker should respond to the inspection request. If it does not, check the
worker and Redis service status and logs.

### Frontend availability

Open `http://127.0.0.1:5173` in a browser, or check the development server from
PowerShell:

```powershell
Invoke-WebRequest -Uri "http://127.0.0.1:5173/"
```

## 10. Troubleshooting Common Setup Problems

- **Compose reports a missing or empty database variable:** Confirm
  `backend\.env` exists and `DATABASE_NAME`, `DATABASE_USER`, and
  `DATABASE_PASSWORD` are set. The password must be non-empty for Compose.
- **Docker commands cannot connect to the engine:** Start Docker Desktop and
  confirm its Linux container engine and WSL2 integration are working.
- **A port is already in use:** Check for another service using the relevant
  port, or set `ROUTEX_POSTGRES_PORT`, `ROUTEX_REDIS_PORT`, or
  `ROUTEX_API_PORT` in the Compose interpolation environment (for example, in
  `backend\.env`, which is passed with `--env-file`). If you change a port, use
  the new host port when connecting from Windows.
- **The API is unhealthy or returns a database error:** Check `db` health and
  logs. Inside Compose the API uses `db:5432`; a Windows-host backend uses
  `localhost:55432` by default when connecting to Compose PostgreSQL.
- **The frontend cannot reach the API:** Confirm the API is running, check
  `VITE_API_BASE_URL` in `frontend\.env` (`8001` for the Compose API or `8000`
  for a locally run API), and restart Vite after changing the value.
- **The Celery worker does not respond:** Check `worker` and `redis` status and
  logs. Compose uses `redis:6379` for the worker. A locally run worker must
  have both Celery URLs in `backend/.env` or its process environment.
- **A database schema or migration is expected:** The repository currently
  contains no business models/tables or Alembic migration revisions. The
  health endpoint checks connectivity only; it does not create tables.

## 11. Stop and Restart Development Services Safely

Stop the Compose services while preserving their named volumes and data:

```powershell
docker compose --env-file backend\.env down
```

Do not add `-v` or `--volumes` if you want to preserve local data. Stop Vite
with `Ctrl+C` in its terminal.

To start the Compose services again:

```powershell
docker compose --env-file backend\.env up -d
```

To restart existing Compose services without removing them:

```powershell
docker compose --env-file backend\.env restart
```

Start the Vite development server again from the frontend directory with
`npm run dev -- --host 127.0.0.1`.

## 12. Next Steps

- Read [Environment Configuration](./environment-configuration.md) for
  environment variables, `.env` loading, ports, and security notes.
- See the repository [README](../README.md) for the project overview and
  quick-start entry point.
- Refer to the [Development Guide](./development-guide.md) and
  [Testing Guide](./testing-guide.md) for detailed development and test
  commands.
- Explore the backend and frontend source directories to continue development.
