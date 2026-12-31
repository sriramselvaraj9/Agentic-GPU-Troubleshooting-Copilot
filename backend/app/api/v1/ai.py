"""AI Copilot endpoints backed by the LangGraph multi-agent workflow."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.ai_deps import build_ai_service
from app.api.deps import get_app_settings, get_current_user
from app.core.config import Settings
from app.core.database import get_db_session
from app.core.rate_limit import enforce_rate_limit
from app.models.user import User
from app.schemas.agent_api import (
    AgentExecutionDetailResponse,
    AIChatRequest,
    AIWorkloadRequest,
)

router = APIRouter(prefix="/ai", tags=["AI Copilot"])


@router.post("/chat", response_model=AgentExecutionDetailResponse)
async def ai_chat(
    payload: AIChatRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> AgentExecutionDetailResponse:
    await enforce_rate_limit(request, bucket="ai_chat", limit_per_minute=40)
    return await build_ai_service(request, session, settings).run_workflow(
        workflow_type="chat",
        user_query=payload.query,
        current_user=current_user,
        workload_id=payload.workload_id,
        incident_id=payload.incident_id,
        logs=payload.logs,
        workload_config=payload.workload_config,
    )


@router.post("/analyze-workload", response_model=AgentExecutionDetailResponse)
async def ai_analyze_workload(
    payload: AIWorkloadRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> AgentExecutionDetailResponse:
    return await build_ai_service(request, session, settings).run_workflow(
        workflow_type="analyze_workload",
        user_query=payload.query or "Analyze workload configuration and VRAM requirements.",
        current_user=current_user,
        workload_id=payload.workload_id,
        workload_config=payload.workload_config,
    )


@router.post("/recommend-gpu", response_model=AgentExecutionDetailResponse)
async def ai_recommend_gpu(
    payload: AIWorkloadRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> AgentExecutionDetailResponse:
    return await build_ai_service(request, session, settings).run_workflow(
        workflow_type="recommend_gpu",
        user_query=payload.query or "Recommend suitable GPUs based on deterministic VRAM math.",
        current_user=current_user,
        workload_id=payload.workload_id,
        workload_config=payload.workload_config,
    )


@router.post("/optimize-workload", response_model=AgentExecutionDetailResponse)
async def ai_optimize_workload(
    payload: AIWorkloadRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> AgentExecutionDetailResponse:
    return await build_ai_service(request, session, settings).run_workflow(
        workflow_type="optimize_workload",
        user_query=payload.query or "Optimize workload GPU utilization and memory efficiency.",
        current_user=current_user,
        workload_id=payload.workload_id,
        workload_config=payload.workload_config,
    )
