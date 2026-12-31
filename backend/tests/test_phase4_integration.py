"""Integration tests for Phase 4 incidents, LangGraph workflows, approvals, and audit logs."""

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
async def test_phase4_incident_investigation_approval_and_audit_flow() -> None:
    settings = get_settings()
    app = create_app(settings=settings)
    transport = ASGITransport(app=app)
    unique = uuid.uuid4().hex[:8]
    email = f"agent_{unique}@example.com"
    password = "TestPassword123!"

    try:
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            reg = await client.post(
                "/api/v1/auth/register",
                json={"email": email, "full_name": "Agent Tester", "password": password},
            )
            assert reg.status_code == 201
            user_id = uuid.UUID(reg.json()["user"]["id"])

            viewer_reg = await client.post(
                "/api/v1/auth/register",
                json={
                    "email": f"viewer_{unique}@example.com",
                    "full_name": "Viewer Only",
                    "password": password,
                },
            )
            assert viewer_reg.status_code == 201
            viewer_headers = {"Authorization": f"Bearer {viewer_reg.json()['access_token']}"}

            async with get_session_factory(settings)() as session:
                await session.execute(
                    update(User).where(User.id == user_id).values(role=UserRole.ENGINEER.value)
                )
                await session.commit()

            login = await client.post(
                "/api/v1/auth/login", json={"email": email, "password": password}
            )
            eng_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

            # 1. Create incident with CUDA OOM log
            inc = await client.post(
                "/api/v1/incidents",
                headers=eng_headers,
                json={
                    "title": f"CUDA OOM crash {unique}",
                    "description": "Job died during backward pass",
                    "severity": "high",
                    "initial_log": (
                        "torch.OutOfMemoryError: CUDA out of memory. "
                        "Tried to allocate 2.40 GiB."
                    ),
                },
            )
            assert inc.status_code == 201, inc.text
            inc_id = inc.json()["id"]

            # 2. Investigate triggers LangGraph workflow and pauses awaiting human approval
            inv = await client.post(
                f"/api/v1/incidents/{inc_id}/investigate", headers=eng_headers
            )
            assert inv.status_code == 200, inv.text
            exec_body = inv.json()
            exec_id = exec_body["id"]
            assert exec_body["status"] == "awaiting_approval"
            assert len(exec_body["messages"]) >= 5
            assert len(exec_body["approvals"]) >= 1
            assert len(exec_body["recommendations"]) >= 1

            # 3. Viewer cannot approve (403)
            denied = await client.post(
                f"/api/v1/executions/{exec_id}/approve",
                headers=viewer_headers,
                json={"comment": "trying to bypass"},
            )
            assert denied.status_code == 403

            # 4. Pending approvals endpoint shows it
            pending = await client.get(
                "/api/v1/executions/approvals/pending", headers=eng_headers
            )
            assert pending.status_code == 200
            assert any(a["execution_id"] == exec_id for a in pending.json())

            # 5. Engineer approves -> executes allowlisted actions & writes audit history
            approved = await client.post(
                f"/api/v1/executions/{exec_id}/approve",
                headers=eng_headers,
                json={"comment": "Approved simulated OOM recovery"},
            )
            assert approved.status_code == 200, approved.text
            done = approved.json()
            assert done["status"] == "completed"
            assert len(done["history"]) >= 2
            assert all(h["status"] == "succeeded" for h in done["history"])

            # 6. Double-approval rejected with 409
            dup = await client.post(
                f"/api/v1/executions/{exec_id}/approve",
                headers=eng_headers,
                json={"comment": "duplicate"},
            )
            assert dup.status_code == 409

            # 7. AI Recommend GPU endpoint returns deterministic simulated inventory comparison
            rec = await client.post(
                "/api/v1/ai/recommend-gpu",
                headers=eng_headers,
                json={
                    "workload_config": {
                        "model_type": "llm",
                        "model_size_params_b": 3.0,
                        "precision": "bf16",
                        "batch_size": 2,
                        "sequence_length": 1024,
                        "gradient_checkpointing": True,
                    }
                },
            )
            assert rec.status_code == 200, rec.text
            assert rec.json()["final_report_json"]["recommended_gpu"] is not None
            assert rec.json()["final_report_json"]["data_provenance"]["inventory_is_simulated"]
    finally:
        await close_qdrant_client()
        await close_redis_client()
        await dispose_engine()
