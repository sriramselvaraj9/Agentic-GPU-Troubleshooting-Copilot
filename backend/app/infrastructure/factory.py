"""Factory selecting the configured GPUProvider."""

from functools import lru_cache

from app.core.config import Settings, get_settings
from app.infrastructure.gpu_provider import GPUProvider
from app.infrastructure.nvml_gpu import NVMLGPUProvider
from app.infrastructure.simulated_gpu import SimulatedGPUProvider


@lru_cache(maxsize=1)
def _cached_provider(provider_name: str, seed: int, gpu_count: int) -> GPUProvider:
    if provider_name == "nvml":
        return NVMLGPUProvider()
    return SimulatedGPUProvider(seed=seed, gpu_count=gpu_count)


def get_gpu_provider(settings: Settings | None = None) -> GPUProvider:
    """Return the active GPUProvider based on configuration."""
    cfg = settings or get_settings()
    return _cached_provider(cfg.gpu_provider, cfg.simulation_seed, cfg.simulation_gpu_count)
