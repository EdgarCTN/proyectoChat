from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from google.genai import errors

from app.ai.factory import get_sql_generator
from app.ai.fake import FakeSqlGenerator
from app.ai.gemini import GeminiSqlGenerator
from app.ai.provider import ProviderError, ProviderNotConfiguredError, QuotaExceededError
from app.main import app
from app.services.schema_description import describe_schema


@pytest.fixture
def client():
    yield TestClient(app)
    app.dependency_overrides.clear()


def use(generator) -> None:
    app.dependency_overrides[get_sql_generator] = lambda: generator


class FailingGenerator:
    def __init__(self, error: type[ProviderError]) -> None:
        self.error = error

    def generate(self, question: str, schema: str):
        raise self.error


def test_returns_generated_sql(client) -> None:
    use(FakeSqlGenerator())
    response = client.post("/api/sql", json={"question": "¿Cuántos pedidos hay?"})
    assert response.status_code == 200
    assert response.json()["sql"].startswith("SELECT")


@pytest.mark.parametrize("question", ["", "  a  ", "x" * 501])
def test_rejects_invalid_questions(client, question: str) -> None:
    use(FakeSqlGenerator())
    assert client.post("/api/sql", json={"question": question}).status_code == 422


@pytest.mark.parametrize(
    ("error", "code"),
    [(QuotaExceededError, 429), (ProviderNotConfiguredError, 503), (ProviderError, 502)],
)
def test_maps_provider_errors(client, error: type[ProviderError], code: int) -> None:
    use(FailingGenerator(error))
    assert client.post("/api/sql", json={"question": "ventas"}).status_code == code


def gemini_with(result) -> GeminiSqlGenerator:
    def generate_content(**kwargs):
        if isinstance(result, Exception):
            raise result
        return SimpleNamespace(text=result)

    models = SimpleNamespace(generate_content=generate_content)
    return GeminiSqlGenerator(SimpleNamespace(models=models), "modelo")


@pytest.mark.parametrize(
    ("result", "expected"),
    [
        (errors.ClientError(429, {"error": {"message": "cuota"}}), QuotaExceededError),
        (errors.ServerError(500, {"error": {"message": "fallo"}}), ProviderError),
        ("esto no es JSON", ProviderError),
        (None, ProviderError),
    ],
)
def test_gemini_translates_failures(result, expected: type[ProviderError]) -> None:
    with pytest.raises(expected):
        gemini_with(result).generate("ventas", "esquema")


def test_schema_only_includes_sales_tables() -> None:
    schema = describe_schema()
    assert "order_items(" in schema and "customers(" in schema
    assert "alembic" not in schema and "password" not in schema
