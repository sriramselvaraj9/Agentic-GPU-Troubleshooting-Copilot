"""GPU inventory and telemetry endpoints."""

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_active_gpu_provider, get_current_user
from app.core.database import get_db_session
from app.infrastructure.gpu_provider import GPUProvider
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.gpu import GPUDetailResponse, GPUMetricResponse, GPUResourceResponse
from app.services.gpu_service import GPUService

router = APIRouter(prefix="/gpus", tags=["GPUs"])


@router.get("", response_model=PaginatedResponse[GPUResourceResponse])
async def list_gpus(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    provider: GPUProvider = Depends(get_active_gpu_provider),
) -> PaginatedResponse[GPUResourceResponse]:
    items, total = await GPUService(session, provider).list_gpus(limit=limit, offset=offset)
    return PaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/{gpu_id}", response_model=GPUDetailResponse)
async def get_gpu(
    gpu_id: uuid.UUID,
    _: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    provider: GPUProvider = Depends(get_active_gpu_provider),
) -> GPUDetailResponse:
    return await GPUService(session, provider).get_gpu(gpu_id)


@router.get("/{gpu_id}/metrics", response_model=list[GPUMetricResponse])
async def get_gpu_metrics(
    gpu_id: uuid.UUID,
    limit: int = Query(default=30, ge=1, le=200),
    sample_new: bool = Query(default=True),
    _: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    provider: GPUProvider = Depends(get_active_gpu_provider),
) -> list[GPUMetricResponse]:
    return await GPUService(session, provider).get_gpu_metrics(
        gpu_id, limit=limit, sample_new=sample_new
    )
