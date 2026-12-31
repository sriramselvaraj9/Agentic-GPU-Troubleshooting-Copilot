"""Incident management and investigation endpoints."""

import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.ai_deps import build_ai_service
from app.api.deps import get_app_settings, get_current_user, require_roles
from app.core.config import Settings
from app.core.database import get_db_session
from app.models.user import User, UserRole
from app.schemas.agent_api import (
    AgentExecutionDetailResponse,
    IncidentCreate,
    IncidentDetailResponse,
    IncidentLogCreate,
    IncidentLogResponse,
    IncidentResponse,
)
from app.schemas.common import PaginatedResponse
from app.services.incident_service import IncidentService

router = APIRouter(prefix="/incidents", tags=["Incidents"])


@router.post("", response_model=IncidentDetailResponse, status_code=status.HTTP_201_CREATED)
async def create_incident(
    payload: IncidentCreate,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ENGINEER)),
    session: AsyncSession = Depends(get_db_session),
) -> IncidentDetailResponse:
    return await IncidentService(session).create_incident(payload, current_user)


@router.get("", response_model=PaginatedResponse[IncidentResponse])
async def list_incidents(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse[IncidentResponse]:
    items, total = await IncidentService(session).list_incidents(
        status_filter=status_filter, limit=limit, offset=offset
    )
    return PaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/{incident_id}", response_model=IncidentDetailResponse)
async def get_incident(
    incident_id: uuid.UUID,
    _: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> IncidentDetailResponse:
    return await IncidentService(session).get_incident(incident_id)


@router.post(
    "/{incident_id}/logs",
    response_model=IncidentLogResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_incident_log(
    incident_id: uuid.UUID,
    payload: IncidentLogCreate,
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ENGINEER)),
    session: AsyncSession = Depends(get_db_session),
) -> IncidentLogResponse:
    return await IncidentService(session).add_log(incident_id, payload)


@router.post("/{incident_id}/investigate", response_model=AgentExecutionDetailResponse)
async def investigate_incident(
    incident_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ENGINEER)),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> AgentExecutionDetailResponse:
    inc = await IncidentService(session).get_incident(incident_id)
    service = build_ai_service(request, session, settings)
    return await service.run_workflow(
        workflow_type="investigate_incident",
        user_query=f"Investigate incident: {inc.title}. {inc.description}",
        current_user=current_user,
        incident_id=incident_id,
    )
