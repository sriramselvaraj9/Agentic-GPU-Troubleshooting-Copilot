"""Health and readiness probe routes."""

from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse

from app.schemas.health import LivenessResponse, ReadinessResponse
from app.services.health_service import HealthService

router = APIRouter(tags=["Health"])


def _get_health_service(request: Request) -> HealthService:
    return request.app.state.health_service


@router.get("/health", response_model=LivenessResponse, status_code=status.HTTP_200_OK)
async def liveness_check(request: Request) -> LivenessResponse:
    """Liveness probe confirming the API process is up."""
    return _get_health_service(request).get_liveness()


@router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    responses={
        status.HTTP_200_OK: {"description": "All dependencies are healthy"},
        status.HTTP_503_SERVICE_UNAVAILABLE: {"description": "One or more dependencies unhealthy"},
    },
)
async def readiness_check(request: Request) -> JSONResponse:
    """Readiness probe checking PostgreSQL, Redis, and Qdrant connectivity."""
    payload, is_ready = await _get_health_service(request).get_readiness()
    http_status = status.HTTP_200_OK if is_ready else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(status_code=http_status, content=payload.model_dump(mode="json"))
