"""Incident management service."""

import hashlib
import uuid

from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models.incident import Incident, IncidentLog
from app.models.user import User
from app.repositories.agent_repo import IncidentRepository
from app.repositories.user_repo import UserRepository
from app.repositories.workload_repo import WorkloadRepository
from app.schemas.agent_api import (
    IncidentCreate,
    IncidentDetailResponse,
    IncidentLogCreate,
    IncidentLogResponse,
    IncidentResponse,
)


class IncidentService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repo = IncidentRepository(session)
        self._users = UserRepository(session)
        self._workloads = WorkloadRepository(session)

    async def create_incident(
        self, payload: IncidentCreate, current_user: User
    ) -> IncidentDetailResponse:
        if payload.project_id is not None:
            project = await self._users.get_project_by_id(payload.project_id)
            if project is None:
                raise AppError(
                    "Referenced project not found.",
                    code="project_not_found",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            project_id = project.id
        else:
            project = await self._users.get_or_create_default_project(current_user)
            project_id = project.id

        if payload.workload_id is not None:
            wl = await self._workloads.get_by_id(payload.workload_id)
            if wl is None:
                raise AppError(
                    "Referenced workload not found.",
                    code="workload_not_found",
                    status_code=status.HTTP_404_NOT_FOUND,
                )

        incident = Incident(
            project_id=project_id,
            workload_id=payload.workload_id,
            title=payload.title,
            description=payload.description,
            category=payload.category,
            severity=payload.severity,
            status="open",
        )
        await self._repo.create(incident)

        logs: list[IncidentLogResponse] = []
        if payload.initial_log:
            raw = payload.initial_log
            log = IncidentLog(
                incident_id=incident.id,
                source="training",
                raw_content=raw,
                log_hash=hashlib.sha256(raw.encode("utf-8")).hexdigest(),
                line_count=len(raw.splitlines()),
            )
            await self._repo.add_log(log)
            logs.append(IncidentLogResponse.model_validate(log))

        await self._session.commit()
        base = IncidentResponse.model_validate(incident)
        return IncidentDetailResponse(**base.model_dump(), logs=logs)

    async def list_incidents(
        self, *, status_filter: str | None = None, limit: int = 50, offset: int = 0
    ) -> tuple[list[IncidentResponse], int]:
        rows, total = await self._repo.list_incidents(
            status=status_filter, limit=limit, offset=offset
        )
        return [IncidentResponse.model_validate(r) for r in rows], total

    async def get_incident(self, incident_id: uuid.UUID) -> IncidentDetailResponse:
        incident = await self._repo.get_by_id(incident_id)
        if incident is None:
            raise AppError(
                f"Incident '{incident_id}' not found.",
                code="incident_not_found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        logs = await self._repo.get_logs(incident.id)
        base = IncidentResponse.model_validate(incident)
        return IncidentDetailResponse(
            **base.model_dump(),
            logs=[IncidentLogResponse.model_validate(lg) for lg in logs],
        )

    async def add_log(
        self, incident_id: uuid.UUID, payload: IncidentLogCreate
    ) -> IncidentLogResponse:
        incident = await self._repo.get_by_id(incident_id)
        if incident is None:
            raise AppError(
                f"Incident '{incident_id}' not found.",
                code="incident_not_found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        log = IncidentLog(
            incident_id=incident.id,
            source=payload.source,
            raw_content=payload.raw_content,
            log_hash=hashlib.sha256(payload.raw_content.encode("utf-8")).hexdigest(),
            line_count=len(payload.raw_content.splitlines()),
        )
        await self._repo.add_log(log)
        await self._session.commit()
        return IncidentLogResponse.model_validate(log)
