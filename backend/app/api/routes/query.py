from typing import Annotated

from fastapi import APIRouter, Depends

from app.ai.factory import get_sql_generator
from app.ai.provider import SqlGenerator
from app.api.dependencies import (
    get_connection_service,
    get_current_user,
    get_history_repository,
    get_rate_limiter,
)
from app.core.config import get_settings
from app.core.database import get_readonly_engine
from app.models.user import User
from app.repositories.history import HistoryRepository
from app.repositories.query import QueryRepository
from app.schemas.query import QueryResponse, QuestionRequest
from app.services.connections import ConnectionService
from app.services.query import QueryService
from app.services.rate_limit import RateLimiter

router = APIRouter(prefix="/api", tags=["query"])


def get_query_repository() -> QueryRepository:
    settings = get_settings()
    return QueryRepository(
        get_readonly_engine(), settings.query_max_rows, settings.query_timeout_ms
    )


def get_query_service(
    generator: Annotated[SqlGenerator, Depends(get_sql_generator)],
    repository: Annotated[QueryRepository, Depends(get_query_repository)],
    history: Annotated[HistoryRepository, Depends(get_history_repository)],
    connections: Annotated[ConnectionService, Depends(get_connection_service)],
) -> QueryService:
    return QueryService(generator, repository, history, connections)


@router.post("/query", response_model=QueryResponse)
def run_query(
    request: QuestionRequest,
    user: Annotated[User, Depends(get_current_user)],
    limiter: Annotated[RateLimiter, Depends(get_rate_limiter)],
    service: Annotated[QueryService, Depends(get_query_service)],
) -> QueryResponse:
    settings = get_settings()
    limiter.check(
        f"query:{user.id}",
        (settings.query_limit_per_minute, 60),
        (settings.query_limit_per_day, 86_400),
    )
    return service.answer(user.id, request.question, request.conversation_id, request.connection_id)
