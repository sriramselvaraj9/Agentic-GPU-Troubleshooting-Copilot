"""Future cloud GPU provider integration interface (e.g. E2E Networks TIR)."""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CloudGPUOffer:
    sku: str
    gpu_model: str
    vram_gb: int
    region: str
    hourly_price_usd: float
    available: bool


class CloudGPUProviderInterface(ABC):
    """Contract for connecting live cloud GPU APIs in future deployments."""

    @abstractmethod
    async def list_offers(self, *, region: str | None = None) -> list[CloudGPUOffer]:
        """Query live GPU instance offers and availability."""
