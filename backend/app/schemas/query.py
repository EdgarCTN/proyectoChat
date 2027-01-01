from typing import Annotated

from pydantic import BaseModel, StringConstraints


class QuestionRequest(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]
    conversation_id: int | None = None
    # Vacío usa la demo de ventas
    connection_id: int | None = None


class QueryResponse(BaseModel):
    sql: str | None
    explanation: str
    columns: list[str] = []
    rows: list[list[str | int | float | bool | None]] = []
    truncated: bool = False
    conversation_id: int | None = None
