import pytest
from sqlalchemy.engine import make_url

from tests.postgres_support import DatabaseSafetyError, parse_test_database_url

pytestmark = pytest.mark.unit


TEST_URL = (
    "postgresql+psycopg://routex_test_user:test-only-secret@"
    "127.0.0.1:55433/routex_test"
)


def test_test_database_url_requires_explicit_configuration() -> None:
    with pytest.raises(DatabaseSafetyError, match="TEST_DATABASE_URL is required"):
        parse_test_database_url(None)


@pytest.mark.parametrize("value", ["", " \t\n"])
def test_blank_test_database_url_is_rejected(value: str) -> None:
    with pytest.raises(DatabaseSafetyError, match="TEST_DATABASE_URL is required"):
        parse_test_database_url(value)


def test_valid_test_database_url_is_parsed_without_reformatting_credentials() -> None:
    url = parse_test_database_url(TEST_URL)

    assert url.drivername == "postgresql+psycopg"
    assert url.host == "127.0.0.1"
    assert url.port == 55433
    assert url.database == "routex_test"
    assert url.username == "routex_test_user"
    assert "test-only-secret" not in url.render_as_string(hide_password=True)


@pytest.mark.parametrize(
    ("value", "message"),
    [
        ("not-a-url", "valid PostgreSQL connection URL"),
        (
            "postgresql://routex_test_user:secret@127.0.0.1:55433/routex_test",
            "driver",
        ),
        (
            "postgresql+psycopg://routex_test_user:secret@127.0.0.1:55432/routex_test",
            "loopback postgres-test service",
        ),
        (
            "postgresql+psycopg://routex_test_user:secret@db.example:55433/routex_test",
            "loopback postgres-test service",
        ),
        (
            "postgresql+psycopg://routex_test_user:secret@127.0.0.1:55433/routex_db",
            "dedicated routex_test database",
        ),
        (
            "postgresql+psycopg://other_user:secret@127.0.0.1:55433/routex_test",
            "dedicated test user and password",
        ),
        (
            "postgresql+psycopg://routex_test_user@127.0.0.1:55433/routex_test",
            "dedicated test user and password",
        ),
    ],
)
def test_unsafe_or_malformed_test_database_urls_are_rejected(
    value: str,
    message: str,
) -> None:
    with pytest.raises(DatabaseSafetyError, match=message) as error:
        parse_test_database_url(value)

    assert "secret" not in str(error.value)


def test_test_database_url_cannot_match_application_database() -> None:
    application_url = make_url(
        "postgresql+psycopg://routex_test_user:app-only@"
        "localhost:55433/routex_test"
    )

    with pytest.raises(DatabaseSafetyError, match="matches the configured application"):
        parse_test_database_url(TEST_URL, application_database_url=application_url)
