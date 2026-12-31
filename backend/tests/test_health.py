"""Unit tests for health endpoints, middleware, and error formatting."""

from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.main import create_app
from app.schemas.health import DependencyStatus
from app.services.health_service import HealthService


async def _healthy(name: str) -> DependencyStatus:
    return DependencyStatus(name=name, status="healthy", latency_ms=1.25)


async def _unhealthy(name: str, error: str) -> DependencyStatus:
    return DependencyStatus(name=name, status="unhealthy", latency_ms=5.0, error=error)


async def test_liveness_endpoint_returns_ok(test_settings: Settings) -> None:
    app = create_app(settings=test_settings, health_service=HealthService(test_settings, checks=[]))
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "GPU Copilot Test"
    assert body["llm_provider"] == "mock"
    assert body["gpu_provider"] == "simulated"
    assert body["is_simulated_gpu"] is True
    assert "X-Request-ID" in response.headers


async def test_request_id_header_is_propagated(test_settings: Settings) -> None:
    app = create_app(settings=test_settings, health_service=HealthService(test_settings, checks=[]))
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health", headers={"X-Request-ID": "trace-123"})

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "trace-123"


async def test_readiness_endpoint_ready_when_all_healthy(test_settings: Settings) -> None:
    service = HealthService(
        test_settings,
        checks=[
            lambda: _healthy("postgres"),
            lambda: _healthy("redis"),
            lambda: _healthy("qdrant"),
        ],
    )
    app = create_app(settings=test_settings, health_service=service)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health/ready")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert [dep["name"] for dep in body["dependencies"]] == ["postgres", "redis", "qdrant"]
    assert all(dep["status"] == "healthy" for dep in body["dependencies"])


async def test_readiness_endpoint_503_when_dependency_unhealthy(test_settings: Settings) -> None:
    service = HealthService(
        test_settings,
        checks=[
            lambda: _healthy("postgres"),
            lambda: _unhealthy("redis", "ConnectionError: refused"),
            lambda: _healthy("qdrant"),
        ],
    )
    app = create_app(settings=test_settings, health_service=service)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    redis_status = next(dep for dep in body["dependencies"] if dep["name"] == "redis")
    assert redis_status["status"] == "unhealthy"
    assert "ConnectionError" in redis_status["error"]


async def test_not_found_returns_normalized_error_envelope(test_settings: Settings) -> None:
    app = create_app(settings=test_settings, health_service=HealthService(test_settings, checks=[]))
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/does-not-exist")

    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "http_404"
    assert body["error"]["request_id"] == response.headers["X-Request-ID"]
