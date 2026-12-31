"""Integration tests verifying live PostgreSQL, Redis, and Qdrant connectivity."""

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import get_settings
from app.core.database import check_postgres, dispose_engine
from app.core.qdrant_client import check_qdrant, close_qdrant_client
from app.core.redis_client import check_redis, close_redis_client
from app.main import create_app


@pytest.mark.integration
async def test_live_dependencies_and_readiness() -> None:
    settings = get_settings()
    try:
        pg = await check_postgres(settings)
        rd = await check_redis(settings)
        qd = await check_qdrant(settings)

        assert pg.status == "healthy", pg.error
        assert rd.status == "healthy", rd.error
        assert qd.status == "healthy", qd.error

        app = create_app(settings=settings)
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/health/ready")

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "ready"
        statuses = {dep["name"]: dep["status"] for dep in body["dependencies"]}
        assert statuses == {"postgres": "healthy", "redis": "healthy", "qdrant": "healthy"}
    finally:
        await close_qdrant_client()
        await close_redis_client()
        await dispose_engine()
