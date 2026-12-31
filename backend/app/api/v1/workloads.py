"""Workload management and deterministic analysis endpoints."""

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    get_active_gpu_provider,
    get_app_settings,
    get_current_user,
    require_roles,
)
from app.core.config import Settings
from app.core.database import get_db_session
from app.infrastructure.gpu_provider import GPUProvider
from app.models.user import User, UserRole
from app.schemas.common import PaginatedResponse
from app.schemas.workload import (
    WorkloadAnalysisResponse,
    WorkloadCreate,
    WorkloadResponse,
    WorkloadUpdate,
)
from app.services.workload_service import WorkloadService

router = APIRouter(prefix="/workloads", tags=["Workloads"])


@router.post("", response_model=WorkloadResponse, status_code=status.HTTP_201_CREATED)
async def create_workload(
    payload: WorkloadCreate,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ENGINEER)),
    session: AsyncSession = Depends(get_db_session),
    provider: GPUProvider = Depends(get_active_gpu_provider),
    settings: Settings = Depends(get_app_settings),
) -> WorkloadResponse:
    return await WorkloadService(session, provider, settings).create_workload(
        payload, current_user
    )


@router.get("", response_model=PaginatedResponse[WorkloadResponse])
async def list_workloads(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    provider: GPUProvider = Depends(get_active_gpu_provider),
    settings: Settings = Depends(get_app_settings),
) -> PaginatedResponse[WorkloadResponse]:
    items, total = await WorkloadService(session, provider, settings).list_workloads(
        status_filter=status_filter, limit=limit, offset=offset
    )
    return PaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/{workload_id}", response_model=WorkloadResponse)
async def get_workload(
    workload_id: uuid.UUID,
    _: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    provider: GPUProvider = Depends(get_active_gpu_provider),
    settings: Settings = Depends(get_app_settings),
) -> WorkloadResponse:
    return await WorkloadService(session, provider, settings).get_workload(workload_id)


@router.patch("/{workload_id}", response_model=WorkloadResponse)
async def update_workload(
    workload_id: uuid.UUID,
    payload: WorkloadUpdate,
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ENGINEER)),
    session: AsyncSession = Depends(get_db_session),
    provider: GPUProvider = Depends(get_active_gpu_provider),
    settings: Settings = Depends(get_app_settings),
) -> WorkloadResponse:
    return await WorkloadService(session, provider, settings).update_workload(
        workload_id, payload
    )


@router.post("/{workload_id}/analyze", response_model=WorkloadAnalysisResponse)
async def analyze_workload(
    workload_id: uuid.UUID,
    _: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    provider: GPUProvider = Depends(get_active_gpu_provider),
    settings: Settings = Depends(get_app_settings),
) -> WorkloadAnalysisResponse:
    return await WorkloadService(session, provider, settings).analyze_workload(workload_id)
