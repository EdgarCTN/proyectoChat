from typing import Annotated

from fastapi import APIRouter, Depends

from app.ai.factory import get_sql_generator
from app.ai.provider import GeneratedSql, SqlGenerator
from app.schemas.query import QuestionRequest
from app.services.sql_generation import SqlGenerationService

router = APIRouter(prefix="/api", tags=["query"])


def get_sql_service(
    generator: Annotated[SqlGenerator, Depends(get_sql_generator)],
) -> SqlGenerationService:
    return SqlGenerationService(generator)


# Por ahora solo genera la consulta: no se ejecuta hasta tener la validación
@router.post("/sql", response_model=GeneratedSql)
def generate_sql(
    request: QuestionRequest,
    service: Annotated[SqlGenerationService, Depends(get_sql_service)],
) -> GeneratedSql:
    return service.generate(request.question)
