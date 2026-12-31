"""Aggregated /api/v1 router."""

from fastapi import APIRouter

from app.api.v1.ai import router as ai_router
from app.api.v1.auth import router as auth_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.executions import router as executions_router
from app.api.v1.gpus import router as gpus_router
from app.api.v1.incidents import router as incidents_router
from app.api.v1.knowledge import router as knowledge_router
from app.api.v1.workloads import router as workloads_router

api_v1_router = APIRouter()
api_v1_router.include_router(auth_router)
api_v1_router.include_router(gpus_router)
api_v1_router.include_router(workloads_router)
api_v1_router.include_router(dashboard_router)
api_v1_router.include_router(knowledge_router)
api_v1_router.include_router(incidents_router)
api_v1_router.include_router(ai_router)
api_v1_router.include_router(executions_router)
