"""Repository for GPUResource and GPUMetric persistence."""

import uuid

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.gpu_provider import GPUInventoryItem, GPUMetricSnapshot
from app.models.gpu import GPUMetric, GPUResource


class GPURepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def count(self) -> int:
        result = await self._session.execute(select(func.count(GPUResource.id)))
        return int(result.scalar_one())

    async def list_all(self, *, limit: int = 50, offset: int = 0) -> tuple[list[GPUResource], int]:
        total = await self.count()
        result = await self._session.execute(
            select(GPUResource).order_by(GPUResource.external_id).limit(limit).offset(offset)
        )
        return list(result.scalars().all()), total

    async def get_by_id(self, gpu_id: uuid.UUID) -> GPUResource | None:
        result = await self._session.execute(select(GPUResource).where(GPUResource.id == gpu_id))
        return result.scalar_one_or_none()

    async def get_by_external_id(self, external_id: str) -> GPUResource | None:
        result = await self._session.execute(
            select(GPUResource).where(GPUResource.external_id == external_id)
        )
        return result.scalar_one_or_none()

    async def upsert_inventory(self, items: list[GPUInventoryItem]) -> list[GPUResource]:
        saved: list[GPUResource] = []
        for item in items:
            existing = await self.get_by_external_id(item.external_id)
            if existing is None:
                existing = GPUResource(
                    external_id=item.external_id,
                    name=item.name,
                    gpu_model=item.gpu_model,
                    vram_total_mb=item.vram_total_mb,
                    compute_capability=item.compute_capability,
                    hourly_cost_usd=item.hourly_cost_usd,
                    status=item.status,
                    provider_type=item.provider_type,
                    is_simulated=item.is_simulated,
                    metadata_json=dict(item.metadata),
                )
                self._session.add(existing)
            else:
                existing.name = item.name
                existing.gpu_model = item.gpu_model
                existing.vram_total_mb = item.vram_total_mb
                existing.compute_capability = item.compute_capability
                existing.hourly_cost_usd = item.hourly_cost_usd
                existing.status = item.status
                existing.provider_type = item.provider_type
                existing.is_simulated = item.is_simulated
                existing.metadata_json = dict(item.metadata)
            saved.append(existing)
        await self._session.flush()
        return saved

    async def record_metrics(self, gpu: GPUResource, snap: GPUMetricSnapshot) -> GPUMetric:
        metric = GPUMetric(
            gpu_id=gpu.id,
            recorded_at=snap.recorded_at,
            utilization_pct=snap.utilization_pct,
            memory_used_mb=snap.memory_used_mb,
            memory_available_mb=snap.memory_available_mb,
            temperature_c=snap.temperature_c,
            power_watts=snap.power_watts,
            cpu_utilization_pct=snap.cpu_utilization_pct,
            ram_utilization_pct=snap.ram_utilization_pct,
            is_simulated=snap.is_simulated,
        )
        self._session.add(metric)
        await self._session.flush()
        return metric

    async def get_metrics_for_gpu(self, gpu_id: uuid.UUID, *, limit: int = 30) -> list[GPUMetric]:
        result = await self._session.execute(
            select(GPUMetric)
            .where(GPUMetric.gpu_id == gpu_id)
            .order_by(desc(GPUMetric.recorded_at))
            .limit(limit)
        )
        return list(reversed(result.scalars().all()))

    async def get_latest_metric(self, gpu_id: uuid.UUID) -> GPUMetric | None:
        result = await self._session.execute(
            select(GPUMetric)
            .where(GPUMetric.gpu_id == gpu_id)
            .order_by(desc(GPUMetric.recorded_at))
            .limit(1)
        )
        return result.scalar_one_or_none()
