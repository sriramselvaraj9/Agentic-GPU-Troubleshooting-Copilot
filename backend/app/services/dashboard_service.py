"""Dashboard aggregation service returning live DB and provider telemetry summaries."""

from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.gpu_provider import GPUProvider
from app.repositories.gpu_repo import GPURepository
from app.repositories.workload_repo import WorkloadRepository
from app.schemas.dashboard import (
    DashboardMetricsResponse,
    DashboardOverviewResponse,
    MetricPoint,
)
from app.services.gpu_service import GPUService


class DashboardService:
    def __init__(self, session: AsyncSession, gpu_provider: GPUProvider) -> None:
        self._session = session
        self._provider = gpu_provider
        self._gpu_service = GPUService(session, gpu_provider)
        self._gpus = GPURepository(session)
        self._workloads = WorkloadRepository(session)

    async def get_overview(
        self,
        *,
        open_incidents: int = 0,
        pending_approvals: int = 0,
    ) -> DashboardOverviewResponse:
        await self._gpu_service.ensure_inventory_synced()
        gpus, total_gpus = await self._gpus.list_all(limit=200, offset=0)
        available_gpus = sum(1 for g in gpus if g.status == "available")

        util_values: list[float] = []
        mem_util_values: list[float] = []
        for gpu in gpus:
            latest = await self._gpus.get_latest_metric(gpu.id)
            if latest is not None:
                util_values.append(latest.utilization_pct)
                if gpu.vram_total_mb > 0:
                    mem_util_values.append((latest.memory_used_mb / gpu.vram_total_mb) * 100.0)

        counts = await self._workloads.status_counts()
        active_workloads = counts.get("running", 0) + counts.get("pending", 0)
        failed_workloads = counts.get("failed", 0)
        total_workloads = sum(counts.values())

        return DashboardOverviewResponse(
            total_gpus=total_gpus,
            available_gpus=available_gpus,
            active_workloads=active_workloads,
            failed_workloads=failed_workloads,
            total_workloads=total_workloads,
            avg_gpu_utilization_pct=round(sum(util_values) / len(util_values), 2)
            if util_values
            else 0.0,
            avg_gpu_memory_utilization_pct=round(
                sum(mem_util_values) / len(mem_util_values), 2
            )
            if mem_util_values
            else 0.0,
            open_incidents=open_incidents,
            pending_approvals=pending_approvals,
            data_source=self._provider.provider_type,
            is_simulated=self._provider.is_simulated,
            generated_at=datetime.now(UTC),
        )

    async def get_metrics(self, *, sample_new: bool = True) -> DashboardMetricsResponse:
        await self._gpu_service.ensure_inventory_synced()
        gpus, _ = await self._gpus.list_all(limit=200, offset=0)
        points: list[MetricPoint] = []

        for gpu in gpus:
            if sample_new:
                snaps = self._provider.get_gpu_metrics(gpu.external_id)
                for snap in snaps:
                    metric = await self._gpus.record_metrics(gpu, snap)
                    points.append(
                        MetricPoint(
                            recorded_at=metric.recorded_at,
                            gpu_id=gpu.external_id,
                            gpu_model=gpu.gpu_model,
                            utilization_pct=metric.utilization_pct,
                            memory_used_mb=metric.memory_used_mb,
                            memory_available_mb=metric.memory_available_mb,
                            temperature_c=metric.temperature_c,
                            power_watts=metric.power_watts,
                            cpu_utilization_pct=metric.cpu_utilization_pct,
                            ram_utilization_pct=metric.ram_utilization_pct,
                            is_simulated=metric.is_simulated,
                        )
                    )
            else:
                latest = await self._gpus.get_latest_metric(gpu.id)
                if latest is not None:
                    points.append(
                        MetricPoint(
                            recorded_at=latest.recorded_at,
                            gpu_id=gpu.external_id,
                            gpu_model=gpu.gpu_model,
                            utilization_pct=latest.utilization_pct,
                            memory_used_mb=latest.memory_used_mb,
                            memory_available_mb=latest.memory_available_mb,
                            temperature_c=latest.temperature_c,
                            power_watts=latest.power_watts,
                            cpu_utilization_pct=latest.cpu_utilization_pct,
                            ram_utilization_pct=latest.ram_utilization_pct,
                            is_simulated=latest.is_simulated,
                        )
                    )
        if sample_new:
            await self._session.commit()

        return DashboardMetricsResponse(
            data_source=self._provider.provider_type,
            is_simulated=self._provider.is_simulated,
            points=points,
        )
