"""Optional NVIDIA NVML GPU provider.

Requires `nvidia-ml-py` and a host with an accessible NVIDIA driver.
Raises RuntimeError on initialization if NVML is unavailable.
"""

from datetime import UTC, datetime

from app.infrastructure.gpu_provider import (
    GPUInventoryItem,
    GPUMetricSnapshot,
    GPUProvider,
)


class NVMLGPUProvider(GPUProvider):
    """Hardware-backed GPU telemetry provider using NVIDIA NVML."""

    def __init__(self) -> None:
        try:
            import pynvml  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError(
                "NVML provider requires optional dependency 'nvidia-ml-py'."
            ) from exc
        self._nvml = pynvml
        try:
            self._nvml.nvmlInit()
        except Exception as exc:
            raise RuntimeError(f"Failed to initialize NVML driver: {exc}") from exc

    @property
    def provider_type(self) -> str:
        return "nvml"

    @property
    def is_simulated(self) -> bool:
        return False

    def _device_count(self) -> int:
        return int(self._nvml.nvmlDeviceGetCount())

    def _index_for(self, external_id: str) -> int:
        if not external_id.startswith("nvml-gpu-"):
            raise KeyError(f"Invalid NVML external_id: {external_id}")
        return int(external_id.removeprefix("nvml-gpu-"))

    def get_gpu_inventory(self) -> list[GPUInventoryItem]:
        items: list[GPUInventoryItem] = []
        for idx in range(self._device_count()):
            handle = self._nvml.nvmlDeviceGetHandleByIndex(idx)
            name = self._nvml.nvmlDeviceGetName(handle)
            if isinstance(name, bytes):
                name = name.decode("utf-8")
            mem = self._nvml.nvmlDeviceGetMemoryInfo(handle)
            major, minor = self._nvml.nvmlDeviceGetCudaComputeCapability(handle)
            items.append(
                GPUInventoryItem(
                    external_id=f"nvml-gpu-{idx}",
                    name=f"nvml-{idx} / {name}",
                    gpu_model=str(name),
                    vram_total_mb=int(mem.total // (1024 * 1024)),
                    compute_capability=f"{major}.{minor}",
                    hourly_cost_usd=None,
                    status="available",
                    provider_type=self.provider_type,
                    is_simulated=False,
                    metadata={"data_source": "nvml"},
                )
            )
        return items

    def _snapshot(self, idx: int, now: datetime) -> GPUMetricSnapshot:
        handle = self._nvml.nvmlDeviceGetHandleByIndex(idx)
        mem = self._nvml.nvmlDeviceGetMemoryInfo(handle)
        util = self._nvml.nvmlDeviceGetUtilizationRates(handle)
        temp = self._nvml.nvmlDeviceGetTemperature(handle, self._nvml.NVML_TEMPERATURE_GPU)
        try:
            power_mw = self._nvml.nvmlDeviceGetPowerUsage(handle)
            power_w: float | None = round(float(power_mw) / 1000.0, 1)
        except Exception:
            power_w = None

        return GPUMetricSnapshot(
            external_id=f"nvml-gpu-{idx}",
            recorded_at=now,
            utilization_pct=float(util.gpu),
            memory_used_mb=int(mem.used // (1024 * 1024)),
            memory_available_mb=int(mem.free // (1024 * 1024)),
            temperature_c=float(temp),
            power_watts=power_w,
            cpu_utilization_pct=0.0,
            ram_utilization_pct=0.0,
            is_simulated=False,
        )

    def get_gpu_metrics(self, external_id: str | None = None) -> list[GPUMetricSnapshot]:
        now = datetime.now(UTC)
        if external_id is not None:
            return [self._snapshot(self._index_for(external_id), now)]
        return [self._snapshot(idx, now) for idx in range(self._device_count())]

    def get_gpu_memory(self, external_id: str) -> tuple[int, int]:
        snap = self.get_gpu_metrics(external_id)[0]
        return snap.memory_used_mb, snap.memory_available_mb

    def get_gpu_utilization(self, external_id: str) -> float:
        return self.get_gpu_metrics(external_id)[0].utilization_pct

    def get_gpu_temperature(self, external_id: str) -> float:
        return self.get_gpu_metrics(external_id)[0].temperature_c
