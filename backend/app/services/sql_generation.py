from app.ai.provider import GeneratedSql, SqlGenerator
from app.services.schema_description import describe_schema
from app.services.sql_validator import validate_sql


class SqlGenerationService:
    def __init__(self, generator: SqlGenerator) -> None:
        self.generator = generator

    def generate(self, question: str) -> GeneratedSql:
        result = self.generator.generate(question, describe_schema())
        if result.sql is None:
            return result
        # La respuesta de la IA no es de confianza, por eso se valida antes de devolverla
        return result.model_copy(update={"sql": validate_sql(result.sql)})
