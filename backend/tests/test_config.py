import os
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import Settings, settings
from app.db.session import database_url

pytestmark = pytest.mark.unit


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "_env_file": None,
        "database_password": "safe-test-password",
    }
    values.update(overrides)
    return Settings(**values)


def _isolated_process_environment() -> dict[str, str]:
    environment = os.environ.copy()
    config_names = {
        "APP_NAME",
        "DATABASE_HOST",
        "DATABASE_PORT",
        "DATABASE_NAME",
        "DATABASE_USER",
        "DATABASE_PASSWORD",
        "CELERY_BROKER_URL",
        "CELERY_RESULT_BACKEND",
        "TEST_DATABASE_URL",
    }
    for name in list(environment):
        if name.upper() in config_names:
            environment.pop(name)

    backend_path = Path(__file__).resolve().parents[1]
    environment["DATABASE_PASSWORD"] = "safe-subprocess-password"
    environment["PYTHONPATH"] = str(backend_path)
    return environment


def _run_isolated_import(
    module: str,
    environment: dict[str, str],
) -> subprocess.CompletedProcess[str]:
    tests_directory = Path(__file__).resolve().parent
    return subprocess.run(
        [sys.executable, "-c", f"import {module}"],
        cwd=tests_directory,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )


def test_settings_loads_environment_values(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_HOST", "settings-test-host")
    monkeypatch.setenv("DATABASE_PASSWORD", "safe-test-password")
    monkeypatch.setenv("CELERY_BROKER_URL", "redis://test-broker/0")
    monkeypatch.setenv("CELERY_RESULT_BACKEND", "redis://test-backend/1")

    configured = Settings(_env_file=None)

    assert configured.database_host == "settings-test-host"
    assert configured.database_password.get_secret_value() == "safe-test-password"
    assert configured.require_celery_urls() == (
        "redis://test-broker/0",
        "redis://test-backend/1",
    )


def test_existing_database_defaults_are_preserved(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name in ("DATABASE_HOST", "DATABASE_PORT", "DATABASE_NAME", "DATABASE_USER"):
        monkeypatch.delenv(name, raising=False)

    configured = Settings(_env_file=None, database_password="safe-test-password")

    assert (
        configured.database_host,
        configured.database_port,
        configured.database_name,
        configured.database_user,
    ) == ("localhost", 5432, "routex_db", "routex_user")


@pytest.mark.parametrize("field", ["database_host", "database_name", "database_user"])
@pytest.mark.parametrize("blank", ["", " \t\n"])
def test_blank_database_settings_are_rejected(field: str, blank: str) -> None:
    with pytest.raises(ValidationError) as error:
        _settings(**{field: blank})

    assert field.upper() in str(error.value)


@pytest.mark.parametrize("password", [None, "", " \t\n"])
def test_missing_or_blank_database_password_is_rejected(password: str | None) -> None:
    with pytest.raises(ValidationError) as error:
        _settings(database_password=password)

    assert "DATABASE_PASSWORD" in str(error.value)


def test_database_url_uses_shared_settings() -> None:
    assert database_url.drivername == "postgresql+psycopg"
    assert database_url.host == settings.database_host
    assert database_url.port == settings.database_port
    assert database_url.database == settings.database_name
    assert database_url.username == settings.database_user
    assert database_url.password == settings.database_password.get_secret_value()


@pytest.mark.parametrize("scheme", ["redis", "rediss"])
def test_valid_redis_urls_preserve_credentials_and_database_path(scheme: str) -> None:
    broker = f"{scheme}://routex_test:broker-test-secret@cache.example:6380/4?ssl_cert_reqs=required"
    result_backend = f"{scheme}://:result-test-secret@cache.example:6381/7"

    configured = _settings(
        celery_broker_url=broker,
        celery_result_backend=result_backend,
    )

    assert configured.require_celery_urls() == (broker, result_backend)


@pytest.mark.parametrize(
    ("broker", "result_backend", "missing_name"),
    [
        (None, "redis://cache.example/1", "CELERY_BROKER_URL"),
        ("redis://cache.example/0", None, "CELERY_RESULT_BACKEND"),
    ],
)
def test_missing_each_required_celery_url_is_rejected(
    broker: str | None,
    result_backend: str | None,
    missing_name: str,
) -> None:
    configured = _settings(
        celery_broker_url=broker,
        celery_result_backend=result_backend,
    )

    with pytest.raises(ValueError, match=missing_name):
        configured.require_celery_urls()


@pytest.mark.parametrize("field", ["celery_broker_url", "celery_result_backend"])
@pytest.mark.parametrize("blank", ["", " \t\n"])
def test_empty_or_whitespace_celery_url_is_rejected_when_required(
    field: str,
    blank: str,
) -> None:
    values: dict[str, object] = {
        "celery_broker_url": "redis://cache.example/0",
        "celery_result_backend": "redis://cache.example/1",
    }
    values[field] = blank
    configured = _settings(**values)

    with pytest.raises(ValueError, match=field.upper()):
        configured.require_celery_urls()


@pytest.mark.parametrize("field", ["celery_broker_url", "celery_result_backend"])
@pytest.mark.parametrize(
    "malformed",
    [
        "not-a-url",
        "http://cache.example/0",
        "redis://cache.example:invalid-port/0",
        "redis://cache.example:70000/0",
        "redis://cache.example/not-a-database",
        "redis://cache example/0",
        "redis://[::1/0",
    ],
)
def test_malformed_or_unsupported_redis_urls_are_rejected(
    field: str,
    malformed: str,
) -> None:
    values: dict[str, object] = {
        "celery_broker_url": "redis://cache.example/0",
        "celery_result_backend": "rediss://cache.example/1",
    }
    values[field] = malformed
    configured = _settings(**values)

    with pytest.raises(ValueError, match=field.upper()):
        configured.require_celery_urls()


@pytest.mark.parametrize("field", ["celery_broker_url", "celery_result_backend"])
@pytest.mark.parametrize("missing_host", ["redis:///0", "redis://:6379/0"])
def test_redis_url_without_hostname_is_rejected(field: str, missing_host: str) -> None:
    values: dict[str, object] = {
        "celery_broker_url": "redis://cache.example/0",
        "celery_result_backend": "redis://cache.example/1",
    }
    values[field] = missing_host
    configured = _settings(**values)

    with pytest.raises(ValueError, match=field.upper()):
        configured.require_celery_urls()


def test_redis_validation_error_does_not_expose_credentials() -> None:
    invalid_url = "redis://routex_test:redis-validation-secret@/0"

    configured = _settings(
        celery_broker_url=invalid_url,
        celery_result_backend="redis://cache.example/1",
    )

    with pytest.raises(ValueError) as error:
        configured.require_celery_urls()

    error_text = str(error.value)
    assert invalid_url not in error_text
    assert "redis-validation-secret" not in error_text


def test_settings_representation_masks_database_and_redis_secrets() -> None:
    configured = _settings(
        database_password="database-repr-secret",
        celery_broker_url="rediss://routex_test:broker-repr-secret@cache.example/0",
        celery_result_backend="rediss://routex_test:backend-repr-secret@cache.example/1",
    )

    rendered = repr(configured)
    assert "database-repr-secret" not in rendered
    assert "broker-repr-secret" not in rendered
    assert "backend-repr-secret" not in rendered


def test_database_validation_error_does_not_expose_password() -> None:
    password = "database-validation-secret"

    with pytest.raises(ValidationError) as error:
        _settings(database_password=password, database_port="not-an-integer")

    assert password not in str(error.value)


def test_fastapi_imports_without_redis_environment() -> None:
    result = _run_isolated_import("app.main", _isolated_process_environment())

    assert result.returncode == 0, "FastAPI import failed without Redis configuration."


def test_celery_import_requires_redis_configuration() -> None:
    result = _run_isolated_import(
        "app.core.celery_app",
        _isolated_process_environment(),
    )

    assert result.returncode != 0
    assert "CELERY_BROKER_URL" in result.stderr


def test_celery_import_rejects_malformed_redis_configuration() -> None:
    environment = _isolated_process_environment()
    environment["CELERY_BROKER_URL"] = "redis://routex_test:safe-test-secret@/0"
    environment["CELERY_RESULT_BACKEND"] = "rediss://cache.example/1"

    result = _run_isolated_import("app.core.celery_app", environment)

    assert result.returncode != 0
    assert "CELERY_BROKER_URL" in result.stderr
    assert "safe-test-secret" not in result.stderr


@pytest.mark.parametrize("scheme", ["redis", "rediss"])
def test_celery_imports_with_valid_redis_configuration(
    scheme: str,
) -> None:
    environment = _isolated_process_environment()
    environment["CELERY_BROKER_URL"] = f"{scheme}://routex_test:broker-test-secret@cache.example/0"
    environment["CELERY_RESULT_BACKEND"] = f"{scheme}://routex_test:backend-test-secret@cache.example/1"

    result = _run_isolated_import("app.core.celery_app", environment)

    assert result.returncode == 0, "Celery import failed with valid Redis URLs."


def test_celery_uses_shared_settings() -> None:
    from app.core.celery_app import celery_app

    broker_url, result_backend = settings.require_celery_urls()

    assert celery_app.conf.broker_url == broker_url
    assert celery_app.conf.result_backend == result_backend
