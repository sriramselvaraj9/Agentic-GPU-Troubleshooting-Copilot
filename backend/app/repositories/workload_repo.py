"""Repository for Workload persistence."""

import uuid

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.workload import Workload


class WorkloadRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, workload: Workload) -> Workload:
        self._session.add(workload)
        await self._session.flush()
        return workload

    async def get_by_id(self, workload_id: uuid.UUID) -> Workload | None:
        result = await self._session.execute(select(Workload).where(Workload.id == workload_id))
        return result.scalar_one_or_none()

    async def list_workloads(
        self,
        *,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Workload], int]:
        filters = []
        if status:
            filters.append(Workload.status == status)
        count_stmt = select(func.count(Workload.id)).where(*filters)
        total = int((await self._session.execute(count_stmt)).scalar_one())
        stmt = (
            select(Workload)
            .where(*filters)
            .order_by(desc(Workload.created_at))
            .limit(limit)
            .offset(offset)
        )
        rows = list((await self._session.execute(stmt)).scalars().all())
        return rows, total

    async def status_counts(self) -> dict[str, int]:
        result = await self._session.execute(
            select(Workload.status, func.count(Workload.id)).group_by(Workload.status)
        )
        return {row[0]: int(row[1]) for row in result.all()}
