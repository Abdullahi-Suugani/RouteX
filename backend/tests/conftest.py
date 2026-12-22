import os
from collections.abc import Iterator
from unittest.mock import MagicMock

import httpx
import pytest
from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import Connection, URL
from sqlalchemy.orm import Session

os.environ.update(
    {
        "DATABASE_HOST": "127.0.0.1",
        "DATABASE_PORT": "55432",
        "DATABASE_NAME": "routex_unit",
        "DATABASE_USER": "routex_unit",
        "DATABASE_PASSWORD": "unit-test-only",
        "CELERY_BROKER_URL": "redis://localhost:56379/0",
        "CELERY_RESULT_BACKEND": "redis://localhost:56379/1",
    }
)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def client() -> Iterator[httpx.AsyncClient]:
    from app.db.session import get_db
    from app.main import app

    fake_session = MagicMock()

    def override_get_db() -> Iterator[MagicMock]:
        yield fake_session

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_get_db

    try:
        transport = httpx.ASGITransport(app=app)
        yield httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        )
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override


@pytest.fixture(scope="session")
def test_database_url() -> URL:
    from app.db.session import database_url as application_database_url
    from tests.postgres_support import DatabaseSafetyError, parse_test_database_url

    try:
        url = parse_test_database_url(
            os.environ.get("TEST_DATABASE_URL"),
            application_database_url=application_database_url,
        )
    except DatabaseSafetyError as error:
        message = str(error)
    else:
        return url

    pytest.fail(message, pytrace=False)


@pytest.fixture(scope="session")
def postgres_engine(test_database_url: URL) -> Iterator[Engine]:
    from sqlalchemy.exc import SQLAlchemyError

    from tests.postgres_support import DatabaseSafetyError

    engine = create_engine(test_database_url, pool_pre_ping=True)
    try:
        try:
            with engine.connect() as connection:
                from tests.postgres_support import verify_test_database_identity

                verify_test_database_identity(connection, test_database_url)
        except DatabaseSafetyError as error:
            pytest.fail(str(error), pytrace=False)
        except SQLAlchemyError:
            pytest.fail(
                "Could not connect to the verified PostgreSQL test service. "
                "Check that postgres-test is running and healthy.",
                pytrace=False,
            )
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def postgres_connection(
    postgres_engine: Engine,
    test_database_url: URL,
) -> Iterator[Connection]:
    from sqlalchemy.exc import SQLAlchemyError

    from tests.postgres_support import DatabaseSafetyError, verify_test_database_identity

    try:
        connection = postgres_engine.connect()
    except SQLAlchemyError:
        pytest.fail(
            "Could not acquire a connection from the PostgreSQL test service.",
            pytrace=False,
        )

    try:
        try:
            verify_test_database_identity(connection, test_database_url)
        except DatabaseSafetyError as error:
            pytest.fail(str(error), pytrace=False)
        except SQLAlchemyError:
            pytest.fail(
                "Could not verify the PostgreSQL test database identity.",
                pytrace=False,
            )
        yield connection
    finally:
        transaction = connection.get_transaction()
        if transaction is not None and transaction.is_active:
            transaction.rollback()
        connection.close()


@pytest.fixture
def postgres_session(postgres_connection: Connection) -> Iterator[Session]:
    session = Session(
        bind=postgres_connection,
        join_transaction_mode="create_savepoint",
    )
    try:
        yield session
    finally:
        session.close()
