from typing import Annotated

from fastapi import APIRouter, Depends

from app.ai.factory import get_sql_generator
from app.ai.provider import SqlGenerator
from app.api.dependencies import get_current_user
from app.core.config import get_settings
from app.core.database import get_readonly_engine
from app.repositories.query import QueryRepository
from app.schemas.query import QueryResponse, QuestionRequest
from app.services.query import QueryService

router = APIRouter(prefix="/api", tags=["query"])


def get_query_repository() -> QueryRepository:
    settings = get_settings()
    return QueryRepository(
        get_readonly_engine(), settings.query_max_rows, settings.query_timeout_ms
    )


def get_query_service(
    generator: Annotated[SqlGenerator, Depends(get_sql_generator)],
    repository: Annotated[QueryRepository, Depends(get_query_repository)],
) -> QueryService:
    return QueryService(generator, repository)


@router.post("/query", response_model=QueryResponse, dependencies=[Depends(get_current_user)])
def run_query(
    request: QuestionRequest,
    service: Annotated[QueryService, Depends(get_query_service)],
) -> QueryResponse:
    return service.answer(request.question)
