# RouteX Infrastructure Guide

This guide describes the local development infrastructure currently defined in
`compose.yaml` and the backend image files. It is not a production deployment
guide. For first-time setup, see [Project Setup](./project-setup.md); for
environment variables and `.env` behavior, see
[Environment Configuration](./environment-configuration.md).

## 1. Infrastructure Architecture Overview

Docker Compose runs four services on its default project network:

- `api`: the FastAPI application, built from `backend/`.
- `db`: PostgreSQL 18.
- `redis`: Redis 7.
- `worker`: the Celery worker, built from the same backend image as `api`.

The optional `testing` profile adds `postgres-test`, a dedicated database
service used only by PostgreSQL integration tests.

The Compose file defines named volumes for PostgreSQL and Redis. The frontend
is not a Compose service; developers run its Vite development server
separately. This configuration is for local development and does not provide
production deployment or orchestration.

## 2. Docker Desktop and WSL2

On Windows, use Docker Desktop with its Linux container engine. The project
setup documentation uses Docker Desktop with WSL2 integration for this
workflow. Start Docker Desktop before running Compose commands.

Run Compose commands from the repository root. Compose must be given
`backend\.env` because it interpolates required database variables from that
file. Prepare the file as described in
[Environment Configuration](./environment-configuration.md); do not place
credentials in this guide.

## 3. Docker Compose Services

| Service | Image/build | Role | Container port | Default host port |
|---|---|---|---:|---:|
| `api` | Built from `./backend` | FastAPI | `8000` | `8001` |
| `db` | `postgres:18-alpine` | PostgreSQL | `5432` | `55432` |
| `postgres-test` | `postgres:18-alpine` | Test-only PostgreSQL (testing profile) | `5432` | `55433` |
| `redis` | `redis:7-alpine` | Celery broker/result store | `6379` | `56379` |
| `worker` | Built from `./backend` | Celery worker | None published | None |

The published host ports are bound to `127.0.0.1`. The host ports for `api`,
`db`, and `redis` are configurable with `ROUTEX_API_PORT`,
`ROUTEX_POSTGRES_PORT`, and `ROUTEX_REDIS_PORT`, respectively.

## 4. Backend Docker Image and Build

`backend/Dockerfile` builds from `python:3.14-slim`, sets a working directory
of `/app`, installs packages from `requirements.txt`, copies `app/`, and
exposes container port `8000`. Its default command starts Uvicorn with
`app.main:app`, binds to `0.0.0.0:8000`, and enables `--reload`.

Both `api` and `worker` build from `./backend`. Compose mounts
`./backend/app` at `/app/app` in both containers. The API's reload option
reloads application changes; the worker command does not enable automatic
reload, so restart the worker after changing task code.

`backend/.dockerignore` excludes environment files, virtual environments,
Python caches, Git data, and test/tool caches from the build context. The
Dockerfile copies only `requirements.txt` and `app/`; it does not bake `.env`
files into the image. Compose passes `backend/.env` to both the API and worker
at runtime, while overriding container database and Celery host values through
the service environment.

## 5. Container Networking and Service Discovery

Compose provides service-name DNS on its project network:

- The API connects to PostgreSQL at `db:5432`.
- The API's configured Celery URLs use `redis:6379`.
- The worker connects to Redis at `redis:6379`.

Compose supplies the API with Celery URL variables, but its current HTTP routes
do not directly use Redis. The sample task uses Redis when invoked from the API
container.

The worker's Compose environment supplies Celery URLs and database settings so
future database-backed tasks can connect to PostgreSQL. Current tasks do not
use the database.

`localhost` inside a container refers to that same container, not another
Compose service. Processes running directly on Windows instead use the
published host ports described below.

## 6. PostgreSQL Configuration and Persistent Storage

The `db` service uses `postgres:18-alpine`. Compose requires
`DATABASE_NAME`, `DATABASE_USER`, and `DATABASE_PASSWORD` for
`POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD`. The API receives the
database settings from `backend/.env`, with its container host and port
overridden to `db` and `5432`.

PostgreSQL's container port is `5432`; its default host mapping is
`127.0.0.1:55432`. A Windows-host backend connecting to Compose PostgreSQL
uses `localhost:55432` by default. A Compose container uses `db:5432`.

The named volume `postgres_data` is mounted at `/var/lib/postgresql`. It
preserves database files across container recreation and ordinary
`docker compose down`. Initial database environment variables do not reset
existing database contents or credentials in a previously initialized
volume.

The database healthcheck runs `pg_isready` with the configured PostgreSQL user
and database every 5 seconds, with a 5-second timeout, 10 retries, and a
10-second start period.

### Isolated PostgreSQL Test Service

The separate `postgres-test` service also uses PostgreSQL 18 but has its own
`routex_test` database, test-only role and password, `postgres_test_data`
volume, and loopback-only host port `55433`. It is not a dependency of the API
or worker and does not share `postgres_data` with the development `db` service.

From the repository root, start only the test service after setting its
test-only credentials in the current PowerShell session:

```powershell
$env:ROUTEX_TEST_DATABASE_USER = 'routex_test_user'
$env:ROUTEX_TEST_DATABASE_PASSWORD = 'replace-with-a-local-test-only-password'
docker compose --profile testing --env-file backend\.env up -d postgres-test
docker compose --profile testing --env-file backend\.env ps postgres-test
```

Set `TEST_DATABASE_URL` to the dedicated endpoint before running integration
tests. Stop the service without removing its volume:

```powershell
docker compose --profile testing --env-file backend\.env stop postgres-test
```

Do not use `docker compose down -v` for test cleanup. Integration tests use
temporary PostgreSQL tables and transaction rollback; they do not drop or reset
the test database. The existing development service and `postgres_data` volume
remain separate.

## 7. Redis Configuration and Persistent Storage

The `redis` service uses `redis:7-alpine` and starts Redis with
`--appendonly yes`. Its container port is `6379`; its default host mapping is
`127.0.0.1:56379`. Containers use `redis:6379`; Windows-host processes use
`localhost:56379` by default.

The named volume `redis_data` is mounted at `/data`, where Redis stores its
persistent data, including the append-only file. The healthcheck runs
`redis-cli ping` every 5 seconds, with a 3-second timeout and 10 retries.

No Redis password or authentication option is configured in Compose.

## 8. Celery Broker, Result Backend, Worker, and Sample Task

The API and worker receive these URLs from Compose:

- Broker: `redis://redis:6379/0`
- Result backend: `redis://redis:6379/1`

Database 0 is used for the broker and database 1 for task results. The
`worker` service starts Celery with
`app.core.celery_app:celery_app`, log level `info`, and a generated worker
hostname. `backend/app/core/celery_app.py` reads both URL variables from the
shared Pydantic Settings instance and raises an error if either is missing. The
worker is configured for JSON task/result serialization and UTC.

The only current task is `add` in `backend/app/tasks.py`; it returns the sum
of two integers. From the repository root, run this optional sample check:

```powershell
docker compose --env-file backend\.env exec -T api python -c "from app.tasks import add; result = add.delay(20, 22); print(result.get(timeout=30))"
```

With the worker and Redis available, the expected result is `42`. This verifies
the sample task path, not a business workflow. For a local Celery process
outside Compose, see the environment guide; the shared settings load values
from `backend/.env` when the process starts from the backend directory.

## 9. Health Checks and Service Dependencies

Compose startup dependencies are:

- `api` waits for `db` and `redis` to report healthy.
- `worker` waits for `redis` to report healthy.

The API healthcheck requests `http://127.0.0.1:8000/health` inside the API
container, with a 3-second request timeout, a 10-second interval, a 5-second
healthcheck timeout, 5 retries, and a 15-second start period. The application
endpoint executes `SELECT 1`; it checks database connectivity, not Redis or
business schema availability.

The worker healthcheck runs Celery `inspect ping` and looks for `pong`, every
30 seconds, with a 10-second timeout, 3 retries, and a 30-second start period.
The database and Redis healthchecks are described in their sections above.

## 10. Port Mappings: Local and Container Connections

| Service | Compose address | Container port | Default Windows address |
|---|---|---:|---|
| PostgreSQL | `db:5432` | `5432` | `127.0.0.1:55432` |
| Redis | `redis:6379` | `6379` | `127.0.0.1:56379` |
| FastAPI | `api:8000` on the Compose network | `8000` | `127.0.0.1:8001` |

The API host port is `8001` by default so a host-run backend can continue to
use `8000`. Override the published ports with the corresponding
`ROUTEX_*_PORT` variable when a host port is already in use. The worker has no
published host port.

## 11. Docker Compose Startup and Shutdown

From the repository root, start or rebuild the stack in the background:

```powershell
docker compose --env-file backend\.env up --build -d
```

To start without rebuilding, or after a normal shutdown:

```powershell
docker compose --env-file backend\.env up -d
```

Stop and remove the Compose containers and network while preserving named
volumes:

```powershell
docker compose --env-file backend\.env down
```

Do not use `down -v` for routine cleanup; it removes the Compose named volumes
and their persisted data.

## 12. Logs, Status, and Troubleshooting

Check service state and health:

```powershell
docker compose --env-file backend\.env ps
```

Follow logs for the services:

```powershell
docker compose --env-file backend\.env logs -f api worker db redis
```

Useful read-only connectivity checks are:

```powershell
docker compose --env-file backend\.env exec db pg_isready
docker compose --env-file backend\.env exec redis redis-cli ping
docker compose --env-file backend\.env exec -T worker celery `
  -A app.core.celery_app:celery_app inspect ping --timeout=5
```

Common problems:

- **Compose reports missing database variables:** Ensure `backend\.env` exists
  and has non-empty database name, user, and password values. Compose needs
  `--env-file backend\.env` for interpolation.
- **The API cannot connect to PostgreSQL:** Inside Compose, use `db:5432`;
  host processes use the mapped host port, `localhost:55432` by default.
- **A service is unhealthy:** Check `ps` and the relevant service logs. The
  API's health endpoint depends on PostgreSQL; the worker healthcheck depends
  on Redis and worker responsiveness.
- **Celery reports missing URLs:** Compose sets the worker's broker and result
  backend variables. A locally run Celery process must have both variables in
  `backend/.env` or its process environment.
- **A port is occupied:** Change the relevant `ROUTEX_*_PORT` value in the
  Compose interpolation environment, then connect to the new host port.

## 13. Data Persistence and Safe Volume Management

`postgres_data` and `redis_data` are named Docker volumes, not bind-mounted
directories in the repository. Ordinary `docker compose down` removes the
containers and network but keeps these named volumes. Recreating services
with the same Compose project retains their data.

Treat volume removal as destructive: `docker compose down -v` deletes the
Compose volumes. Do not use it as a troubleshooting shortcut or routine
shutdown step. The repository does not configure automated backups or a
restore procedure, so volume persistence is not a backup strategy.

## 14. Security Considerations and Current Limitations

- The host-published service ports bind to `127.0.0.1`, limiting host access to
  loopback by default. This is not a replacement for production network
  controls.
- Redis has no configured password or authentication. Do not expose this
  development service to an untrusted network.
- Compose supplies PostgreSQL credentials through environment variables and
  passes `backend/.env` to the API. `.dockerignore` excludes environment files
  from the build context, and `.gitignore` excludes `.env` files while
  allowing `.env.example`.
- The Dockerfile has no `USER` instruction. The backend image therefore uses
  its base image's default user; the Celery worker currently runs as root.
- The API container runs Uvicorn with `--reload`. Dependencies are installed
  from `requirements.txt`; the Dockerfile does not install from the separate
  lock file.
- Compose does not configure TLS, Redis authentication, Docker secrets,
  resource limits, automated database backups, monitoring, or production
  orchestration.

These are development settings, not production hardening or a production
readiness claim.

## 15. Future Infrastructure Improvements

Potential future work, not currently configured, includes:

- Run API and worker containers as a dedicated non-root user.
- Define a production-specific server command without development reload.
- Pin and regularly update container and Python dependency versions.
- Add secret management and Redis authentication/TLS where appropriate.
- Establish and test PostgreSQL backup and restore procedures.
- Add resource limits and operational monitoring/logging.
- Define a production deployment and orchestration configuration separately
  from local Compose.

These are recommendations only; the current infrastructure remains the local
development setup described in this guide.
