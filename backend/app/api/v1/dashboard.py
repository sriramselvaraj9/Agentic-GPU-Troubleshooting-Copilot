"""Dashboard overview and aggregated metrics endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_active_gpu_provider, get_current_user
from app.core.database import get_db_session
from app.infrastructure.gpu_provider import GPUProvider
from app.models.user import User
from app.repositories.agent_repo import AgentExecutionRepository, IncidentRepository
from app.schemas.dashboard import DashboardMetricsResponse, DashboardOverviewResponse
from app.services.dashboard_service import DashboardService

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/overview", response_model=DashboardOverviewResponse)
async def dashboard_overview(
    _: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    provider: GPUProvider = Depends(get_active_gpu_provider),
) -> DashboardOverviewResponse:
    open_incidents = await IncidentRepository(session).count_open()
    pending_approvals = await AgentExecutionRepository(session).count_pending_approvals()
    return await DashboardService(session, provider).get_overview(
        open_incidents=open_incidents,
        pending_approvals=pending_approvals,
    )


@router.get("/metrics", response_model=DashboardMetricsResponse)
async def dashboard_metrics(
    sample_new: bool = Query(default=True),
    _: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    provider: GPUProvider = Depends(get_active_gpu_provider),
) -> DashboardMetricsResponse:
    return await DashboardService(session, provider).get_metrics(sample_new=sample_new)
