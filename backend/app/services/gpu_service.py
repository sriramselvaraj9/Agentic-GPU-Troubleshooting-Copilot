"""Service for GPU inventory sync, telemetry collection, and retrieval."""

import uuid

from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.infrastructure.gpu_provider import GPUProvider
from app.models.gpu import GPUResource
from app.repositories.gpu_repo import GPURepository
from app.schemas.gpu import GPUDetailResponse, GPUMetricResponse, GPUResourceResponse


def _to_gpu_response(gpu: GPUResource) -> GPUResourceResponse:
    return GPUResourceResponse(
        id=gpu.id,
        external_id=gpu.external_id,
        name=gpu.name,
        gpu_model=gpu.gpu_model,
        vram_total_mb=gpu.vram_total_mb,
        vram_total_gb=round(gpu.vram_total_mb / 1024.0, 2),
        compute_capability=gpu.compute_capability,
        hourly_cost_usd=gpu.hourly_cost_usd,
        status=gpu.status,
        provider_type=gpu.provider_type,
        is_simulated=gpu.is_simulated,
        metadata_json=gpu.metadata_json,
        created_at=gpu.created_at,
        updated_at=gpu.updated_at,
    )


class GPUService:
    def __init__(self, session: AsyncSession, provider: GPUProvider) -> None:
        self._session = session
        self._provider = provider
        self._repo = GPURepository(session)

    async def ensure_inventory_synced(self) -> None:
        """Populate GPU inventory from the active provider if empty."""
        if await self._repo.count() == 0:
            items = self._provider.get_gpu_inventory()
            gpus = await self._repo.upsert_inventory(items)
            for gpu in gpus:
                snaps = self._provider.get_gpu_metrics(gpu.external_id)
                for snap in snaps:
                    await self._repo.record_metrics(gpu, snap)
            await self._session.commit()

    async def list_gpus(
        self, *, limit: int = 50, offset: int = 0
    ) -> tuple[list[GPUResourceResponse], int]:
        await self.ensure_inventory_synced()
        gpus, total = await self._repo.list_all(limit=limit, offset=offset)
        return [_to_gpu_response(gpu) for gpu in gpus], total

    async def get_gpu(self, gpu_id: uuid.UUID) -> GPUDetailResponse:
        await self.ensure_inventory_synced()
        gpu = await self._repo.get_by_id(gpu_id)
        if gpu is None:
            raise AppError(
                f"GPU '{gpu_id}' not found.",
                code="gpu_not_found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        latest = await self._repo.get_latest_metric(gpu.id)
        base = _to_gpu_response(gpu)
        return GPUDetailResponse(
            **base.model_dump(),
            latest_metric=GPUMetricResponse.model_validate(latest) if latest else None,
        )

    async def get_gpu_metrics(
        self, gpu_id: uuid.UUID, *, limit: int = 30, sample_new: bool = True
    ) -> list[GPUMetricResponse]:
        await self.ensure_inventory_synced()
        gpu = await self._repo.get_by_id(gpu_id)
        if gpu is None:
            raise AppError(
                f"GPU '{gpu_id}' not found.",
                code="gpu_not_found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        if sample_new:
            for snap in self._provider.get_gpu_metrics(gpu.external_id):
                await self._repo.record_metrics(gpu, snap)
            await self._session.commit()
        rows = await self._repo.get_metrics_for_gpu(gpu.id, limit=limit)
        return [GPUMetricResponse.model_validate(row) for row in rows]
