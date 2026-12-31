"""Repositories for incidents, agent executions, recommendations, approvals, and history."""

import uuid

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.agent import AgentExecution, AgentMessage
from app.models.execution import ExecutionApproval, ExecutionHistory, Recommendation
from app.models.incident import Incident, IncidentLog


class IncidentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, incident: Incident) -> Incident:
        self._session.add(incident)
        await self._session.flush()
        return incident

    async def add_log(self, log: IncidentLog) -> IncidentLog:
        self._session.add(log)
        await self._session.flush()
        return log

    async def get_by_id(self, incident_id: uuid.UUID) -> Incident | None:
        result = await self._session.execute(select(Incident).where(Incident.id == incident_id))
        return result.scalar_one_or_none()

    async def list_incidents(
        self, *, status: str | None = None, limit: int = 50, offset: int = 0
    ) -> tuple[list[Incident], int]:
        filters = [Incident.status == status] if status else []
        total = int(
            (
                await self._session.execute(select(func.count(Incident.id)).where(*filters))
            ).scalar_one()
        )
        rows = list(
            (
                await self._session.execute(
                    select(Incident)
                    .where(*filters)
                    .order_by(desc(Incident.created_at))
                    .limit(limit)
                    .offset(offset)
                )
            )
            .scalars()
            .all()
        )
        return rows, total

    async def get_logs(self, incident_id: uuid.UUID) -> list[IncidentLog]:
        result = await self._session.execute(
            select(IncidentLog)
            .where(IncidentLog.incident_id == incident_id)
            .order_by(IncidentLog.created_at)
        )
        return list(result.scalars().all())

    async def count_open(self) -> int:
        result = await self._session.execute(
            select(func.count(Incident.id)).where(Incident.status.in_(["open", "investigating"]))
        )
        return int(result.scalar_one())


class AgentExecutionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, execution: AgentExecution) -> AgentExecution:
        self._session.add(execution)
        await self._session.flush()
        return execution

    async def get_by_id(self, execution_id: uuid.UUID) -> AgentExecution | None:
        result = await self._session.execute(
            select(AgentExecution).where(AgentExecution.id == execution_id)
        )
        return result.scalar_one_or_none()

    async def list_executions(
        self, *, status: str | None = None, limit: int = 50, offset: int = 0
    ) -> tuple[list[AgentExecution], int]:
        filters = [AgentExecution.status == status] if status else []
        total = int(
            (
                await self._session.execute(select(func.count(AgentExecution.id)).where(*filters))
            ).scalar_one()
        )
        rows = list(
            (
                await self._session.execute(
                    select(AgentExecution)
                    .where(*filters)
                    .order_by(desc(AgentExecution.created_at))
                    .limit(limit)
                    .offset(offset)
                )
            )
            .scalars()
            .all()
        )
        return rows, total

    async def add_messages(self, messages: list[AgentMessage]) -> None:
        self._session.add_all(messages)
        await self._session.flush()

    async def get_messages(self, execution_id: uuid.UUID) -> list[AgentMessage]:
        result = await self._session.execute(
            select(AgentMessage)
            .where(AgentMessage.execution_id == execution_id)
            .order_by(AgentMessage.step_order)
        )
        return list(result.scalars().all())

    async def add_recommendations(self, recs: list[Recommendation]) -> None:
        self._session.add_all(recs)
        await self._session.flush()

    async def get_recommendations(self, execution_id: uuid.UUID) -> list[Recommendation]:
        result = await self._session.execute(
            select(Recommendation).where(Recommendation.execution_id == execution_id)
        )
        return list(result.scalars().all())

    async def add_approvals(self, approvals: list[ExecutionApproval]) -> None:
        self._session.add_all(approvals)
        await self._session.flush()

    async def get_approvals(self, execution_id: uuid.UUID) -> list[ExecutionApproval]:
        result = await self._session.execute(
            select(ExecutionApproval)
            .where(ExecutionApproval.execution_id == execution_id)
            .order_by(ExecutionApproval.created_at)
        )
        return list(result.scalars().all())

    async def list_pending_approvals(self) -> list[ExecutionApproval]:
        result = await self._session.execute(
            select(ExecutionApproval)
            .where(ExecutionApproval.status == "pending")
            .order_by(desc(ExecutionApproval.created_at))
        )
        return list(result.scalars().all())

    async def count_pending_approvals(self) -> int:
        result = await self._session.execute(
            select(func.count(ExecutionApproval.id)).where(ExecutionApproval.status == "pending")
        )
        return int(result.scalar_one())

    async def add_history(self, entries: list[ExecutionHistory]) -> None:
        self._session.add_all(entries)
        await self._session.flush()

    async def get_history(self, execution_id: uuid.UUID) -> list[ExecutionHistory]:
        result = await self._session.execute(
            select(ExecutionHistory)
            .where(ExecutionHistory.execution_id == execution_id)
            .order_by(ExecutionHistory.created_at)
        )
        return list(result.scalars().all())
