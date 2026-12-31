"""Kubernetes GPU monitoring integration interface (interface only — no live cluster calls)."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class K8sGPUPodStatus:
    namespace: str
    pod_name: str
    node_name: str
    phase: str
    requested_gpus: int
    metadata: dict[str, Any]


class KubernetesGPUInterface(ABC):
    """Future adapter contract for Kubernetes GPU node/pod monitoring."""

    @abstractmethod
    async def list_gpu_pods(self, namespace: str | None = None) -> list[K8sGPUPodStatus]:
        """List pods requesting NVIDIA GPU resources."""

    @abstractmethod
    async def get_pod_logs(self, namespace: str, pod_name: str, *, tail_lines: int = 200) -> str:
        """Fetch recent container logs for a GPU workload pod."""
