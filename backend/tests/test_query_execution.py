import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection

from app.ai.factory import get_sql_generator
from app.ai.fake import FakeSqlGenerator
from app.api.dependencies import get_current_user
from app.core.database import get_readonly_engine
from app.main import app
from app.repositories.query import QueryFailedError, QueryRepository, QueryTimeoutError


@pytest.fixture
def repository(reader: Connection) -> QueryRepository:
    return QueryRepository(get_readonly_engine(), max_rows=5, timeout_ms=500)


def test_returns_columns_and_json_values(repository: QueryRepository) -> None:
    result = repository.run(
        "SELECT ordered_on, 1.50 AS price, 'NaN'::numeric AS bad FROM orders "
        "WHERE status LIKE 'comp%' ORDER BY id LIMIT 1"
    )
    assert result.columns == ["ordered_on", "price", "bad"]
    assert len(result.rows[0][0]) == 10
    assert result.rows[0][1:] == [1.5, None]
    assert not result.truncated


def test_limits_the_number_of_rows(repository: QueryRepository) -> None:
    result = repository.run("SELECT id FROM orders ORDER BY id")
    assert result.rows == [[1], [2], [3], [4], [5]]
    assert result.truncated


# Estas consultas no pasan el validador: se prueban aquí las barreras que quedan detrás
def test_stops_slow_queries(repository: QueryRepository) -> None:
    with pytest.raises(QueryTimeoutError):
        repository.run("SELECT pg_sleep(3)")


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM orders",
        "SELECT 1; DELETE FROM orders",
        "WITH d AS (DELETE FROM orders RETURNING *) SELECT * FROM d",
        "SELECT lo_create(0)",
        "SELECT * FROM public.alembic_version",
    ],
)
def test_database_rejects_writes_and_private_tables(repository: QueryRepository, sql: str) -> None:
    with pytest.raises(QueryFailedError):
        repository.run(sql)
    # La conexión debe quedar utilizable después del error
    assert repository.run("SELECT 1").rows == [[1]]


def test_endpoint_runs_the_query(reader: Connection) -> None:
    app.dependency_overrides[get_sql_generator] = FakeSqlGenerator
    app.dependency_overrides[get_current_user] = lambda: None
    try:
        response = TestClient(app).post("/api/query", json={"question": "cuántos pedidos"})
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 200
    assert response.json()["rows"] == [[1500]]
