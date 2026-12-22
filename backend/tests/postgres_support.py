"""Safety checks shared by PostgreSQL integration tests."""

from typing import NamedTuple

from sqlalchemy import text
from sqlalchemy.exc import ArgumentError
from sqlalchemy.engine import Connection, URL, make_url


TEST_DATABASE_NAME = "routex_test"
TEST_DATABASE_USER = "routex_test_user"
TEST_DATABASE_HOSTS = {"127.0.0.1", "localhost"}
TEST_DATABASE_PORT = 55433
POSTGRESQL_SERVER_PORT = 5432
POSTGRESQL_MAJOR_VERSION = 18


class DatabaseSafetyError(RuntimeError):
    """Raised when a connection cannot be proven to target the test service."""


class DatabaseIdentity(NamedTuple):
    database: str
    username: str
    server_address: str | None
    server_port: int | None
    server_version: int


def _normalized_host(host: str | None) -> str | None:
    if host == "localhost":
        return "127.0.0.1"
    return host


def parse_test_database_url(
    value: str | None,
    *,
    application_database_url: URL | None = None,
) -> URL:
    """Parse and restrict TEST_DATABASE_URL to the isolated local test service."""

    if value is None or not value.strip():
        raise DatabaseSafetyError(
            "TEST_DATABASE_URL is required for PostgreSQL integration tests."
        )

    try:
        url = make_url(value)
        port = url.port
    except (ArgumentError, TypeError, ValueError):
        raise DatabaseSafetyError(
            "TEST_DATABASE_URL must be a valid PostgreSQL connection URL."
        ) from None

    if url.drivername != "postgresql+psycopg":
        raise DatabaseSafetyError(
            "TEST_DATABASE_URL must use the postgresql+psycopg driver."
        )
    if url.database != TEST_DATABASE_NAME:
        raise DatabaseSafetyError(
            "TEST_DATABASE_URL must target the dedicated routex_test database."
        )
    if url.host not in TEST_DATABASE_HOSTS or port != TEST_DATABASE_PORT:
        raise DatabaseSafetyError(
            "TEST_DATABASE_URL must target the loopback postgres-test service "
            "on port 55433."
        )
    if url.username != TEST_DATABASE_USER or not url.password:
        raise DatabaseSafetyError(
            "TEST_DATABASE_URL must contain the dedicated test user and password."
        )

    if application_database_url is not None:
        same_endpoint = (
            _normalized_host(url.host)
            == _normalized_host(application_database_url.host)
            and port == application_database_url.port
        )
        if same_endpoint and url.database == application_database_url.database:
            raise DatabaseSafetyError(
                "TEST_DATABASE_URL matches the configured application database."
            )

    return url


def verify_test_database_identity(
    connection: Connection,
    url: URL,
) -> DatabaseIdentity:
    """Verify the connected server before any test schema objects are created."""

    row = connection.execute(
        text(
            """
            SELECT current_database(), current_user, inet_server_addr()::text,
                   inet_server_port(), current_setting('server_version_num')::integer
            """
        )
    ).one()
    identity = DatabaseIdentity(
        database=row[0],
        username=row[1],
        server_address=row[2],
        server_port=row[3],
        server_version=row[4],
    )

    if (
        identity.database != TEST_DATABASE_NAME
        or identity.username != url.username
        or identity.server_address is None
        or identity.server_port != POSTGRESQL_SERVER_PORT
        or identity.server_version // 10000 != POSTGRESQL_MAJOR_VERSION
    ):
        raise DatabaseSafetyError(
            "Connected PostgreSQL identity does not match the isolated "
            "RouteX PostgreSQL 18 test service."
        )

    return identity
