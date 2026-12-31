"""Abstract GPUProvider interface and shared telemetry dataclasses."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(frozen=True, slots=True)
class GPUInventoryItem:
    """Hardware specification record returned by a GPUProvider."""

    external_id: str
    name: str
    gpu_model: str
    vram_total_mb: int
    compute_capability: str | None
    hourly_cost_usd: float | None
    status: str
    provider_type: str
    is_simulated: bool
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class GPUMetricSnapshot:
    """Point-in-time GPU and host telemetry snapshot."""

    external_id: str
    recorded_at: datetime
    utilization_pct: float
    memory_used_mb: int
    memory_available_mb: int
    temperature_c: float
    power_watts: float | None
    cpu_utilization_pct: float
    ram_utilization_pct: float
    is_simulated: bool


class GPUProvider(ABC):
    """Contract implemented by simulated, NVML, and future cloud GPU providers."""

    @property
    @abstractmethod
    def provider_type(self) -> str:
        """Short identifier such as 'simulated' or 'nvml'."""

    @property
    @abstractmethod
    def is_simulated(self) -> bool:
        """True when telemetry is generated synthetically rather than read from hardware."""

    @abstractmethod
    def get_gpu_inventory(self) -> list[GPUInventoryItem]:
        """Return available GPU devices and their specifications."""

    @abstractmethod
    def get_gpu_metrics(self, external_id: str | None = None) -> list[GPUMetricSnapshot]:
        """Return latest metrics for all GPUs or a single device by external_id."""

    @abstractmethod
    def get_gpu_memory(self, external_id: str) -> tuple[int, int]:
        """Return (memory_used_mb, memory_available_mb) for the specified GPU."""

    @abstractmethod
    def get_gpu_utilization(self, external_id: str) -> float:
        """Return GPU compute utilization percentage (0-100)."""

    @abstractmethod
    def get_gpu_temperature(self, external_id: str) -> float:
        """Return GPU temperature in Celsius."""
