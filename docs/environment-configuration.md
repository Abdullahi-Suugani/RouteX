# RouteX Environment Configuration

## Purpose

RouteX uses environment variables to configure runtime services without
hard-coding database credentials, network addresses, or service URLs in source
code.

The configured environment files are:

- `backend/.env` for backend and Docker Compose configuration
- `frontend/.env` for frontend build-time configuration

Example files are committed to the repository:

- `backend/.env.example`
- `frontend/.env.example`

Actual `.env` files are ignored by Git and must be created locally.

## Security

Never commit a real password, API key, token, or other secret. Keep the
following files out of version control:

- `backend/.env`
- `frontend/.env`
- Any other file containing real environment values

The root `.gitignore` excludes `.env` and `.env.*`, while allowing
`.env.example` files to be committed. From the repository root, list tracked
environment files with:

```powershell
git ls-files | Select-String '(^|/)\.env($|\.)'
```

Ignored files can still be tracked if they were committed previously.
`.gitignore` does not automatically untrack them.

Do not place `.env` contents in screenshots, chat messages, tickets, or source
code. Use clearly marked placeholder values when sharing examples.

## Backend Configuration

The backend loads settings in `backend/app/core/config.py` through Pydantic
Settings. It reads variables from `backend/.env` when commands are run from the
`backend` directory.

| Variable | Required | Default or behavior | Purpose |
|---|---:|---|---|
| `APP_NAME` | No | `RouteX API` | Declared setting; currently unused by the FastAPI app, so changing it does not change the displayed API title |
| `DATABASE_HOST` | No | `localhost` | PostgreSQL host |
| `DATABASE_PORT` | No | `5432` | PostgreSQL port |
| `DATABASE_NAME` | No | `routex_db` | PostgreSQL database name |
| `DATABASE_USER` | No | `routex_user` | PostgreSQL user |
| `DATABASE_PASSWORD` | Yes | No default | PostgreSQL password |
| `DATABASE_POOL_SIZE` | No | `5` | Persistent SQLAlchemy connection pool size |
| `DATABASE_MAX_OVERFLOW` | No | `10` | Temporary connections allowed above the pool size |
| `DATABASE_POOL_TIMEOUT_SECONDS` | No | `30` | Seconds to wait for a pooled connection |
| `DATABASE_POOL_RECYCLE_SECONDS` | No | `1800` | Connection age in seconds before recycling; `-1` disables age-based recycling |
| `CELERY_BROKER_URL` | Yes for Celery | No default | Celery Redis broker URL |
| `CELERY_RESULT_BACKEND` | Yes for Celery | No default | Celery Redis result backend URL |

The Pydantic settings model is the shared configuration source for the API,
database session, and Celery application. Unknown environment variables are
ignored. Celery URL values are optional while importing the API, but both are
required when the Celery application starts.

The database pool uses SQLAlchemy's connection health check and the pool values
above. Pool size and timeout must be positive, overflow cannot be negative, and
recycle accepts `-1` or a positive number.

Pydantic Settings loads all backend settings from `.env` relative to the process
working directory. Running a backend command from the `backend` directory makes
that file `backend/.env`. Docker Compose supplies the same settings through the
API and worker environments. The application does not log passwords, tokens,
or complete credential-bearing URLs.

### PostgreSQL Connection Settings

SQLAlchemy constructs a PostgreSQL connection using the
`postgresql+psycopg` driver:

- `DATABASE_HOST`
- `DATABASE_PORT`
- `DATABASE_NAME`
- `DATABASE_USER`
- `DATABASE_PASSWORD`

The PostgreSQL container listens on port `5432`. The Compose API connects to it
over the Compose network using host `db` and port `5432`. Compose maps the
container port to Windows host port `55432` by default, bound to
`127.0.0.1`.

For a backend process running directly on Windows and connecting to the
Compose PostgreSQL service, use `localhost` and the mapped host port:

```text
DATABASE_HOST=localhost
DATABASE_PORT=55432
DATABASE_NAME=routex_db
DATABASE_USER=routex_user
DATABASE_PASSWORD=<LOCAL-DEVELOPMENT-PASSWORD>
```

The mapping can be changed with `ROUTEX_POSTGRES_PORT`; use that configured
host port instead of `55432`. A separately installed local PostgreSQL instance
may instead use `localhost:5432`.

Replace `<LOCAL-DEVELOPMENT-PASSWORD>` with a local development password. Do
not reuse or document a real credential.

### Redis Connection Settings

Redis has no separate host, port, and password variables in the application
configuration. Celery uses full Redis URLs for broker and result access.

The backend example uses Redis on Windows host port `56379`:

```text
CELERY_BROKER_URL=redis://localhost:56379/0
CELERY_RESULT_BACKEND=redis://localhost:56379/1
```

The host port defaults to `56379` and can be changed with
`ROUTEX_REDIS_PORT`. These `localhost` URLs are for processes running outside
Compose; containers use the Compose service hostname and container port shown
below.

Database number `0` is used for the broker and database number `1` is used for
the result backend. The current Compose Redis service has no password or
authentication settings configured.

### Celery Broker and Result Backend

Both Celery variables must be present in the environment or `backend/.env` when
initializing the Celery application:

```text
CELERY_BROKER_URL=<BROKER-URL>
CELERY_RESULT_BACKEND=<RESULT-BACKEND-URL>
```

To run a local Celery worker against the Compose Redis service, start it from
the `backend` directory after creating `backend/.env`. The shared settings
module loads the variables from that file. These example URLs contain no
credentials; replace port `56379` if `ROUTEX_REDIS_PORT` is overridden:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m celery -A app.core.celery_app:celery_app worker --loglevel=info
```

Inside Compose, `compose.yaml` overrides both Celery values and the container
database host/port for the API and worker:

```text
CELERY_BROKER_URL=redis://redis:6379/0
CELERY_RESULT_BACKEND=redis://redis:6379/1
DATABASE_HOST=db
DATABASE_PORT=5432
```

In this container network context, `redis` is the Compose service name rather
than `localhost`.

To clear the variables from the current PowerShell session after stopping a
locally run worker:

```powershell
Remove-Item Env:CELERY_BROKER_URL
Remove-Item Env:CELERY_RESULT_BACKEND
```

## Frontend Configuration

The frontend reads `VITE_API_BASE_URL` through Vite's `import.meta.env`.
`frontend/src/lib/api.ts` removes trailing slashes and throws a configuration
error if the value is missing. It sends API requests to
`<VITE_API_BASE_URL>/<path>`.

| Variable | Required | Default or behavior | Purpose |
|---|---:|---|---|
| `VITE_API_BASE_URL` | Yes for API requests | No default | Base URL for backend HTTP requests |

The example uses:

```text
VITE_API_BASE_URL=http://127.0.0.1:8000
```

Use port `8000` when the backend is run locally with Uvicorn. If the API is
served by the Compose `api` service, its host-mapped port is `8001` by default,
so the local frontend can use:

```text
VITE_API_BASE_URL=http://127.0.0.1:8001
```

Vite environment values can be included in browser-delivered frontend code.
Do not put secrets into `VITE_*` variables.

## Docker Compose Configuration

Run Compose from the repository root. The current configuration requires
`backend/.env` and uses these database variables from it:

- `DATABASE_NAME`
- `DATABASE_USER`
- `DATABASE_PASSWORD`

Compose uses `DATABASE_NAME`, `DATABASE_USER`, and `DATABASE_PASSWORD` to
initialize the PostgreSQL container. It also passes `backend/.env` to the API
container, and overrides container networking values for database and Redis
hosts.

These Compose-only variables control host port mapping:

| Variable | Required | Default | Purpose |
|---|---:|---|---|
| `ROUTEX_POSTGRES_PORT` | No | `55432` | Windows host port mapped to PostgreSQL container port `5432` |
| `ROUTEX_REDIS_PORT` | No | `56379` | Host port mapped to Redis container port `6379` |
| `ROUTEX_API_PORT` | No | `8001` | Host port mapped to API container port `8000` |

`ROUTEX_POSTGRES_PORT`, `ROUTEX_REDIS_PORT`, and `ROUTEX_API_PORT` are optional
and are read by Compose interpolation. They do not need to be added to
`backend/.env` unless an override is needed.

Compose service ports are:

| Service | Container port | Default host port |
|---|---:|---:|
| PostgreSQL | `5432` | `55432` on `127.0.0.1` (overridable with `ROUTEX_POSTGRES_PORT`) |
| Redis | `6379` | `56379` on `127.0.0.1` |
| FastAPI | `8000` | `8001` on `127.0.0.1` |

The worker is not exposed as a host port.

## Creating Local Environment Files

Use PowerShell from the repository root.

### Backend

```powershell
Copy-Item backend\.env.example backend\.env
```

Edit `backend\.env` and set at least `DATABASE_PASSWORD` to a local-only
placeholder or development value. Preserve placeholder or example values for
database credentials until they are intentionally changed for local use.

For the local Docker Compose stack, the following database variables must all
be set in `backend\.env`:

- `DATABASE_NAME`
- `DATABASE_USER`
- `DATABASE_PASSWORD`

Do not commit the completed file.

### Frontend

```powershell
Copy-Item frontend\.env.example frontend\.env
```

The default example targets the local Uvicorn backend on port `8000`. For the
Docker API, change only `VITE_API_BASE_URL` to
`http://127.0.0.1:8001`.

Vite reads frontend environment files at startup/build time, so restart the
Vite development server after changing `frontend\.env`. Values prefixed with
`VITE_` are public browser configuration and must not contain secrets.

## Running with Docker Compose

Start the stack with:

```powershell
docker compose --env-file backend\.env up --build
```

Compose requires `backend\.env` because database settings are interpolated for
the PostgreSQL service. Check service status with:

```powershell
docker compose --env-file backend\.env ps
```

Stop the stack without deleting local volumes:

```powershell
docker compose --env-file backend\.env down
```

Do not add `-v` or `--volumes` unless data deletion is explicitly intended.

## Running the Backend Locally

From the repository root:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Pydantic Settings loads backend settings from `.env` relative to this working
directory, so it resolves to `backend\.env`. The API and Celery application use
the same settings implementation; Celery startup reports a clear error if its
two required URLs are absent.

## Verifying Configuration Safely

### Check File and Variable Presence

These PowerShell commands verify that files exist and required variable names
are present without printing values:

```powershell
Test-Path backend\.env
Test-Path frontend\.env

$requiredKeys = @(
  'DATABASE_PASSWORD',
  'DATABASE_NAME',
  'DATABASE_USER'
)

$backendValues = Get-Content backend\.env |
  Where-Object { $_ -match '=' } |
  ForEach-Object { ($_ -split '=', 2)[0].Trim() }

foreach ($key in $requiredKeys) {
  [PSCustomObject]@{
    Variable = $key
    Present = $backendValues -contains $key
  }
}
```

This confirms key presence only. It does not validate whether a credential is
correct.

### Verify Compose Configuration and Services

Validate interpolation and service names without printing resolved secret
values:

```powershell
docker compose --env-file backend\.env config --services
docker compose --env-file backend\.env ps
```

Do not run `docker compose config` with the intention of sharing or pasting its
output; resolved output can include environment values.

### Verify the API

For a backend running directly on port `8000`:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/"
Invoke-RestMethod -Uri "http://127.0.0.1:8000/health"
```

For the Compose API on port `8001`:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8001/"
Invoke-RestMethod -Uri "http://127.0.0.1:8001/health"
```

The `/health` endpoint checks the configured database dependency. The API
container should also report service health through its Docker Compose
healthcheck.

### Verify Redis and Celery

Check Redis from the host:

```powershell
docker compose --env-file backend\.env exec redis redis-cli ping
```

Check the Celery worker:

```powershell
docker compose --env-file backend\.env exec -T worker celery `
  -A app.core.celery_app:celery_app inspect ping --timeout=5
```

The worker inspection should report a reachable worker. This command is a
runtime check and may fail if the worker is not running or Redis is unavailable.

## Missing or Unclear Configuration

The repository does not define a separate root environment file for Compose.
All database credentials are currently expected in `backend/.env`.

The example backend file does not define credentials or TLS settings for Redis.
The current Compose Redis service runs without authentication, and no
application setting supports a separate Redis username or password variable.

The backend settings class is the central source for database, application, and
Celery variables. The Compose worker receives the database settings as well as
the Celery URLs so future database-backed tasks can use the same configuration.
