import httpx
import pytest

pytestmark = pytest.mark.unit


@pytest.mark.anyio
async def test_root_endpoint(client: httpx.AsyncClient) -> None:
    async with client:
        response = await client.get("/")

    assert response.status_code == 200
    assert response.json() == {
        "message": "Welcome to RouteX API",
        "status": "running",
    }


@pytest.mark.anyio
async def test_health_endpoint_uses_database_dependency_override(
    client: httpx.AsyncClient,
) -> None:
    async with client:
        response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "service": "RouteX API",
        "database": "connected",
    }
