"""Unit tests for GPUProvider implementations."""

import pytest

from app.infrastructure.nvml_gpu import NVMLGPUProvider
from app.infrastructure.simulated_gpu import SimulatedGPUProvider


def test_simulated_provider_inventory_and_metrics() -> None:
    provider = SimulatedGPUProvider(seed=42, gpu_count=4)
    assert provider.provider_type == "simulated"
    assert provider.is_simulated is True

    inventory = provider.get_gpu_inventory()
    assert len(inventory) == 4
    assert all(item.is_simulated for item in inventory)

    first_id = inventory[0].external_id
    metrics = provider.get_gpu_metrics(first_id)
    assert len(metrics) == 1
    snap = metrics[0]
    assert snap.is_simulated is True
    assert 0.0 <= snap.utilization_pct <= 100.0
    assert snap.memory_used_mb + snap.memory_available_mb == inventory[0].vram_total_mb
    assert 20.0 <= snap.temperature_c <= 100.0

    used, avail = provider.get_gpu_memory(first_id)
    assert used + avail == inventory[0].vram_total_mb
    assert 0.0 <= provider.get_gpu_utilization(first_id) <= 100.0
    assert provider.get_gpu_temperature(first_id) > 0.0


def test_simulated_provider_unknown_gpu_raises_key_error() -> None:
    provider = SimulatedGPUProvider(seed=1, gpu_count=2)
    with pytest.raises(KeyError):
        provider.get_gpu_metrics("does-not-exist")


def test_nvml_provider_raises_when_unavailable() -> None:
    # In CPU-only CI/dev containers without nvidia-ml-py or GPU driver, NVML fails cleanly.
    with pytest.raises(RuntimeError):
        NVMLGPUProvider()
