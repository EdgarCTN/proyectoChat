from collections.abc import Callable

from app.ai.provider import SqlGenerator
from app.repositories.history import ConversationMismatchError, HistoryRepository
from app.repositories.query import QueryRepository, QueryResult
from app.schemas.query import QueryResponse
from app.services.connections import ConnectionService
from app.services.schema_description import describe_external_schema, describe_schema
from app.services.sql_validator import validate_sql


class QueryService:
    def __init__(
        self,
        generator: SqlGenerator,
        repository: QueryRepository,
        history: HistoryRepository,
        connections: ConnectionService,
    ) -> None:
        self.generator = generator
        self.repository = repository
        self.history = history
        self.connections = connections

    def answer(
        self,
        user_id: int,
        question: str,
        conversation_id: int | None,
        connection_id: int | None = None,
    ) -> QueryResponse:
        # Se comprueba antes de llamar a la IA para no gastar cuota en una solicitud inválida
        if conversation_id is not None:
            if self.history.get(user_id, conversation_id).connection_id != connection_id:
                raise ConversationMismatchError
        description, validate, run = self._source(user_id, connection_id)
        generated = self.generator.generate(question, description)
        response = QueryResponse(sql=None, explanation=generated.explanation)
        if generated.sql is not None:
            # La respuesta de la IA no es de confianza, por eso se valida antes de ejecutarla
            response.sql = validate(generated.sql)
            result = run(response.sql)
            response.columns = result.columns
            response.rows = result.rows
            response.truncated = result.truncated
        response.conversation_id = self.history.save(
            user_id, conversation_id, question, response.sql, response.explanation, connection_id
        )
        return response

    def _source(
        self, user_id: int, connection_id: int | None
    ) -> tuple[str, Callable[[str], str], Callable[[str], QueryResult]]:
        """Esquema para la IA, validador y ejecución de la base elegida."""
        if connection_id is None:
            return describe_schema(), validate_sql, self.repository.run
        target = self.connections.target(user_id, connection_id)
        database = self.connections.database
        schema = database.read_schema(target)
        return (
            describe_external_schema(schema),
            lambda sql: validate_sql(sql, schema.tables.keys(), "public", schema.blocked_columns),
            lambda sql: database.run(target, sql),
        )
