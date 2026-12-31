from app.ai.provider import SqlGenerator
from app.repositories.query import QueryRepository
from app.schemas.query import QueryResponse
from app.services.schema_description import describe_schema
from app.services.sql_validator import validate_sql


class QueryService:
    def __init__(self, generator: SqlGenerator, repository: QueryRepository) -> None:
        self.generator = generator
        self.repository = repository

    def answer(self, question: str) -> QueryResponse:
        generated = self.generator.generate(question, describe_schema())
        if generated.sql is None:
            return QueryResponse(sql=None, explanation=generated.explanation)
        # La respuesta de la IA no es de confianza, por eso se valida antes de ejecutarla
        sql = validate_sql(generated.sql)
        result = self.repository.run(sql)
        return QueryResponse(
            sql=sql,
            explanation=generated.explanation,
            columns=result.columns,
            rows=result.rows,
            truncated=result.truncated,
        )
