from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.core.database import get_engine
from app.repositories.health import HealthRepository
from app.schemas.health import HealthResponse
from app.services.health import HealthService

router = APIRouter(prefix="/api", tags=["health"])


def get_health_service() -> HealthService:
    return HealthService(HealthRepository(get_engine()))


@router.get("/health", response_model=HealthResponse)
def read_health(
    response: Response,
    service: Annotated[HealthService, Depends(get_health_service)],
) -> HealthResponse:
    result = service.check()
    if result.status == "error":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return result
