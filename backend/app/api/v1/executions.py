"""Agent execution history and human-in-the-loop approval endpoints."""

import uuid

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.ai_deps import build_ai_service
from app.api.deps import get_app_settings, get_current_user, require_roles
from app.core.config import Settings
from app.core.database import get_db_session
from app.models.user import User, UserRole
from app.schemas.agent_api import (
    AgentExecutionDetailResponse,
    AgentExecutionResponse,
    ApprovalDecisionRequest,
    ExecutionApprovalResponse,
)
from app.schemas.common import PaginatedResponse

router = APIRouter(prefix="/executions", tags=["Agent Executions & Approvals"])


@router.get("", response_model=PaginatedResponse[AgentExecutionResponse])
async def list_executions(
    request: Request,
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> PaginatedResponse[AgentExecutionResponse]:
    items, total = await build_ai_service(request, session, settings).list_executions(
        status_filter=status_filter, limit=limit, offset=offset
    )
    return PaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/approvals/pending", response_model=list[ExecutionApprovalResponse])
async def list_pending_approvals(
    request: Request,
    _: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> list[ExecutionApprovalResponse]:
    return await build_ai_service(request, session, settings).list_pending_approvals()


@router.get("/{execution_id}", response_model=AgentExecutionDetailResponse)
async def get_execution(
    execution_id: uuid.UUID,
    request: Request,
    _: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> AgentExecutionDetailResponse:
    return await build_ai_service(request, session, settings).get_execution_detail(execution_id)


@router.post("/{execution_id}/approve", response_model=AgentExecutionDetailResponse)
async def approve_execution(
    execution_id: uuid.UUID,
    payload: ApprovalDecisionRequest,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ENGINEER)),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> AgentExecutionDetailResponse:
    return await build_ai_service(request, session, settings).decide_execution(
        execution_id=execution_id,
        approved=True,
        reviewer=current_user,
        comment=payload.comment,
    )


@router.post("/{execution_id}/reject", response_model=AgentExecutionDetailResponse)
async def reject_execution(
    execution_id: uuid.UUID,
    payload: ApprovalDecisionRequest,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ENGINEER)),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> AgentExecutionDetailResponse:
    return await build_ai_service(request, session, settings).decide_execution(
        execution_id=execution_id,
        approved=False,
        reviewer=current_user,
        comment=payload.comment,
    )
