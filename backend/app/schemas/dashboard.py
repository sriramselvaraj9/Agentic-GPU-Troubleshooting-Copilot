"""Dashboard overview and aggregated metrics schemas."""

from datetime import datetime

from pydantic import BaseModel


class DashboardOverviewResponse(BaseModel):
    total_gpus: int
    available_gpus: int
    active_workloads: int
    failed_workloads: int
    total_workloads: int
    avg_gpu_utilization_pct: float
    avg_gpu_memory_utilization_pct: float
    open_incidents: int
    pending_approvals: int
    data_source: str
    is_simulated: bool
    generated_at: datetime


class MetricPoint(BaseModel):
    recorded_at: datetime
    gpu_id: str
    gpu_model: str
    utilization_pct: float
    memory_used_mb: int
    memory_available_mb: int
    temperature_c: float
    power_watts: float | None
    cpu_utilization_pct: float
    ram_utilization_pct: float
    is_simulated: bool


class DashboardMetricsResponse(BaseModel):
    data_source: str
    is_simulated: bool
    points: list[MetricPoint]
