"""Integration tests for Phase 3 Knowledge APIs (upload, dedup, search, reindex, delete)."""

import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import update

from app.core.config import get_settings
from app.core.database import dispose_engine, get_session_factory
from app.core.qdrant_client import close_qdrant_client
from app.core.redis_client import close_redis_client
from app.main import create_app
from app.models.user import User, UserRole


@pytest.mark.integration
async def test_knowledge_upload_dedup_search_reindex_delete() -> None:
    settings = get_settings()
    app = create_app(settings=settings)
    transport = ASGITransport(app=app)
    unique = uuid.uuid4().hex[:8]
    email = f"rag_{unique}@example.com"
    password = "TestPassword123!"

    try:
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            reg = await client.post(
                "/api/v1/auth/register",
                json={"email": email, "full_name": "RAG Tester", "password": password},
            )
            assert reg.status_code == 201
            user_id = uuid.UUID(reg.json()["user"]["id"])
            viewer_headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

            # Viewer cannot upload
            denied = await client.post(
                "/api/v1/knowledge/upload",
                headers=viewer_headers,
                files={"file": ("note.txt", b"CUDA OOM note", "text/plain")},
            )
            assert denied.status_code == 403

            async with get_session_factory(settings)() as session:
                await session.execute(
                    update(User).where(User.id == user_id).values(role=UserRole.ENGINEER.value)
                )
                await session.commit()

            login = await client.post(
                "/api/v1/auth/login", json={"email": email, "password": password}
            )
            headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

            content = (
                f"Runbook {unique}: CUDA out of memory troubleshooting guide. "
                "Reduce batch size, enable bf16 mixed precision, and activate gradient "
                "checkpointing to cut activation memory during PyTorch training."
            ).encode()

            up1 = await client.post(
                "/api/v1/knowledge/upload",
                headers=headers,
                files={"file": (f"oom_{unique}.md", content, "text/markdown")},
                data={"title": f"OOM Runbook {unique}", "is_sample": "true"},
            )
            assert up1.status_code == 201, up1.text
            doc_id = up1.json()["id"]
            assert up1.json()["status"] == "indexed"
            assert up1.json()["is_sample"] is True

            # Duplicate content returns same document_id (dedup by SHA-256)
            up2 = await client.post(
                "/api/v1/knowledge/upload",
                headers=headers,
                files={"file": (f"dup_{unique}.md", content, "text/markdown")},
            )
            assert up2.status_code == 201
            assert up2.json()["id"] == doc_id

            listing = await client.get("/api/v1/knowledge/documents", headers=headers)
            assert listing.status_code == 200
            assert any(item["id"] == doc_id for item in listing.json()["items"])

            search = await client.post(
                "/api/v1/knowledge/search",
                headers=headers,
                json={"query": f"Runbook {unique} CUDA out of memory batch size", "top_k": 3},
            )
            assert search.status_code == 200
            s_body = search.json()
            assert s_body["evidence_sufficient"] is True
            assert s_body["citations"][0]["document_id"] == doc_id

            reindex = await client.post(
                f"/api/v1/knowledge/documents/{doc_id}/reindex?chunk_size=300&chunk_overlap=50",
                headers=headers,
            )
            assert reindex.status_code == 200
            assert reindex.json()["chunk_size"] == 300

            delete = await client.delete(
                f"/api/v1/knowledge/documents/{doc_id}", headers=headers
            )
            assert delete.status_code == 204
    finally:
        await close_qdrant_client()
        await close_redis_client()
        await dispose_engine()
