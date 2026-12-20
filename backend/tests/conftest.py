import os
from collections.abc import Iterator
from unittest.mock import MagicMock

import httpx
import pytest

os.environ.update(
    {
        "DATABASE_HOST": "127.0.0.1",
        "DATABASE_PORT": "55433",
        "DATABASE_NAME": "routex_test",
        "DATABASE_USER": "routex_test",
        "DATABASE_PASSWORD": "pytest-only",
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
