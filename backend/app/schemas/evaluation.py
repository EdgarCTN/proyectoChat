from pydantic import BaseModel


class CaseResult(BaseModel):
    id: str
    question: str
    status: str
    seconds: float
    sql: str | None


class ModelReport(BaseModel):
    model: str
    total: int
    correct: int
    average_seconds: float
    max_seconds: float
    cases: list[CaseResult]
