from app.ai.provider import SqlGenerator
from app.repositories.history import HistoryRepository
from app.repositories.query import QueryRepository
from app.schemas.query import QueryResponse
from app.services.schema_description import describe_schema
from app.services.sql_validator import validate_sql


class QueryService:
    def __init__(
        self, generator: SqlGenerator, repository: QueryRepository, history: HistoryRepository
    ) -> None:
        self.generator = generator
        self.repository = repository
        self.history = history

    def answer(self, user_id: int, question: str, conversation_id: int | None) -> QueryResponse:
        # Se comprueba antes de llamar a la IA para no gastar cuota en una solicitud inválida
        if conversation_id is not None:
            self.history.get(user_id, conversation_id)
        generated = self.generator.generate(question, describe_schema())
        response = QueryResponse(sql=None, explanation=generated.explanation)
        if generated.sql is not None:
            # La respuesta de la IA no es de confianza, por eso se valida antes de ejecutarla
            response.sql = validate_sql(generated.sql)
            result = self.repository.run(response.sql)
            response.columns = result.columns
            response.rows = result.rows
            response.truncated = result.truncated
        response.conversation_id = self.history.save(
            user_id, conversation_id, question, response.sql, response.explanation
        )
        return response
