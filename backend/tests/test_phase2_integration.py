"""Integration tests for Phase 2 auth, RBAC, GPU, workload, and dashboard APIs."""

import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import update

from app.core.config import get_settings
from app.core.database import dispose_engine, get_session_factory
from app.core.redis_client import close_redis_client
from app.main import create_app
from app.models.user import User, UserRole


@pytest.mark.integration
async def test_phase2_auth_rbac_gpus_workloads_dashboard() -> None:
    settings = get_settings()
    app = create_app(settings=settings)
    transport = ASGITransport(app=app)
    unique = uuid.uuid4().hex[:8]
    email = f"eng_{unique}@example.com"
    password = "TestPassword123!"

    try:
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # 1. Self-registration forbids role field
            bad_reg = await client.post(
                "/api/v1/auth/register",
                json={
                    "email": f"bad_{unique}@example.com",
                    "full_name": "Bad Actor",
                    "password": password,
                    "role": "admin",
                },
            )
            assert bad_reg.status_code == 422

            # 2. Valid registration always yields least-privilege viewer role
            reg = await client.post(
                "/api/v1/auth/register",
                json={"email": email, "full_name": "Phase Two User", "password": password},
            )
            assert reg.status_code == 201, reg.text
            reg_body = reg.json()
            assert reg_body["user"]["role"] == "viewer"
            access_token = reg_body["access_token"]
            refresh_token = reg_body["refresh_token"]

            viewer_headers = {"Authorization": f"Bearer {access_token}"}

            # 3. /auth/me works
            me = await client.get("/api/v1/auth/me", headers=viewer_headers)
            assert me.status_code == 200
            assert me.json()["email"] == email

            # 4. Refresh token rotation invalidates previous refresh token
            ref = await client.post(
                "/api/v1/auth/refresh", json={"refresh_token": refresh_token}
            )
            assert ref.status_code == 200
            new_refresh = ref.json()["refresh_token"]
            assert new_refresh != refresh_token

            reused = await client.post(
                "/api/v1/auth/refresh", json={"refresh_token": refresh_token}
            )
            assert reused.status_code == 401

            # 5. Viewer CANNOT create workloads (403)
            denied = await client.post(
                "/api/v1/workloads",
                headers=viewer_headers,
                json={
                    "name": "Denied Job",
                    "model_type": "llm",
                    "model_size_params_b": 7.0,
                },
            )
            assert denied.status_code == 403

            # 6. GPUs & Dashboard work for authenticated viewer and clearly label simulated data
            gpus_resp = await client.get("/api/v1/gpus", headers=viewer_headers)
            assert gpus_resp.status_code == 200
            gpus_data = gpus_resp.json()
            assert gpus_data["total"] >= 1
            first_gpu = gpus_data["items"][0]
            assert first_gpu["is_simulated"] is True

            gpu_detail = await client.get(
                f"/api/v1/gpus/{first_gpu['id']}", headers=viewer_headers
            )
            assert gpu_detail.status_code == 200
            assert gpu_detail.json()["latest_metric"]["is_simulated"] is True

            gpu_metrics = await client.get(
                f"/api/v1/gpus/{first_gpu['id']}/metrics?limit=5", headers=viewer_headers
            )
            assert gpu_metrics.status_code == 200
            assert len(gpu_metrics.json()) >= 1

            # 7. Promote test user to engineer in DB and login to verify RBAC + workloads
            user_id = uuid.UUID(reg_body["user"]["id"])
            async with get_session_factory(settings)() as session:
                await session.execute(
                    update(User).where(User.id == user_id).values(role=UserRole.ENGINEER.value)
                )
                await session.commit()

            login = await client.post(
                "/api/v1/auth/login", json={"email": email, "password": password}
            )
            assert login.status_code == 200
            eng_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
            eng_refresh = login.json()["refresh_token"]

            created = await client.post(
                "/api/v1/workloads",
                headers=eng_headers,
                json={
                    "name": f"llama-7b-ft-{unique}",
                    "framework": "pytorch",
                    "model_type": "llm",
                    "model_size_params_b": 7.0,
                    "batch_size": 2,
                    "sequence_length": 2048,
                    "precision": "bf16",
                    "optimizer": "adamw",
                    "gradient_checkpointing": True,
                    "num_workers": 4,
                    "status": "running",
                },
            )
            assert created.status_code == 201, created.text
            wl_id = created.json()["id"]

            updated = await client.patch(
                f"/api/v1/workloads/{wl_id}",
                headers=eng_headers,
                json={"batch_size": 4, "gradient_accumulation_steps": 2},
            )
            assert updated.status_code == 200
            assert updated.json()["batch_size"] == 4

            analysis = await client.post(
                f"/api/v1/workloads/{wl_id}/analyze", headers=eng_headers
            )
            assert analysis.status_code == 200, analysis.text
            a_body = analysis.json()
            assert a_body["effective_batch_size"] == 8
            assert a_body["vram_estimate"]["total_required_gb"] > 0
            assert len(a_body["vram_estimate"]["assumptions"]) >= 4
            assert a_body["is_simulated_inventory"] is True

            overview = await client.get("/api/v1/dashboard/overview", headers=eng_headers)
            assert overview.status_code == 200
            assert overview.json()["is_simulated"] is True
            assert overview.json()["total_gpus"] >= 1

            dash_metrics = await client.get("/api/v1/dashboard/metrics", headers=eng_headers)
            assert dash_metrics.status_code == 200
            assert dash_metrics.json()["is_simulated"] is True

            # 8. Logout revokes refresh token
            out = await client.post("/api/v1/auth/logout", json={"refresh_token": eng_refresh})
            assert out.status_code == 204
            after_out = await client.post(
                "/api/v1/auth/refresh", json={"refresh_token": eng_refresh}
            )
            assert after_out.status_code == 401
    finally:
        await close_redis_client()
        await dispose_engine()
