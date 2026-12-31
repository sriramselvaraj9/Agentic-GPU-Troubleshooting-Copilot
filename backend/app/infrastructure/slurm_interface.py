"""Slurm HPC GPU scheduling integration interface (interface only — no live cluster calls)."""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SlurmJobStatus:
    job_id: str
    name: str
    state: str
    partition: str
    gpu_count: int
    node_list: str


class SlurmClusterInterface(ABC):
    """Future adapter contract for Slurm GPU cluster monitoring."""

    @abstractmethod
    async def list_jobs(self, *, partition: str | None = None) -> list[SlurmJobStatus]:
        """List queued or running Slurm GPU jobs."""

    @abstractmethod
    async def get_job_stderr(self, job_id: str, *, max_bytes: int = 65536) -> str:
        """Read bounded stderr log snippet for a Slurm job."""
