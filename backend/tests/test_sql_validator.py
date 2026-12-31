import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection

from app.ai.factory import get_sql_generator
from app.ai.provider import GeneratedSql
from app.api.dependencies import get_current_user
from app.main import app
from app.services.sql_validator import UnsafeQueryError, validate_sql

SAFE = [
    "SELECT * FROM orders",
    "SELECT count(*) FROM sales.orders;",
    "SELECT p.name, SUM(i.quantity) AS units FROM products p "
    "JOIN order_items i ON i.product_id = p.id GROUP BY p.name ORDER BY units DESC LIMIT 3",
    "WITH monthly AS (SELECT date_trunc('month', ordered_on)::date AS month, count(*) AS total "
    "FROM orders GROUP BY 1) SELECT month, total, lag(total) OVER (ORDER BY month) FROM monthly",
    "SELECT to_char(ordered_on, 'YYYY-MM'), extract(year FROM ordered_on) FROM orders "
    "WHERE ordered_on >= current_date - INTERVAL '30 days'",
    "SELECT coalesce(city, 'x') || upper(name), "
    "CASE WHEN id > 5 THEN round(id / 2.0, 1) ELSE 0 END FROM customers "
    "WHERE city ILIKE 'l%' AND id IN (SELECT customer_id FROM orders)",
    "SELECT city FROM customers UNION SELECT category FROM products",
    "SELECT count(*) FILTER (WHERE status = 'cancelled') FROM orders",
]

ATTACKS = [
    "DELETE FROM orders",
    "UPDATE orders SET status = 'x'",
    "INSERT INTO orders VALUES (1)",
    "DROP TABLE orders",
    "TRUNCATE orders",
    "GRANT SELECT ON orders TO public",
    "SET ROLE postgres",
    "COPY orders TO '/tmp/x'",
    "DO $$ BEGIN END $$",
    "VACUUM",
    "SELECT 1; DROP TABLE orders",
    "SELECT * FROM orders; --\nDELETE FROM orders",
    "WITH d AS (DELETE FROM orders RETURNING *) SELECT * FROM d",
    "SELECT * INTO copy FROM orders",
    "SELECT * FROM orders FOR UPDATE",
    "SELECT pg_sleep(10)",
    "SELECT pg_read_file('/etc/passwd')",
    "SELECT lo_create(0)",
    "SELECT set_config('statement_timeout', '0', false)",
    "SELECT query_to_xml('DELETE FROM orders', true, true, '')",
    "SELECT dblink('x', 'y')",
    "SELECT public.count(*) FROM orders",
    "SELECT repeat('a', 1000000000)",
    "SELECT * FROM generate_series(1, 1000000000)",
    "SELECT current_user",
    "SELECT user",
    "SELECT session_user FROM orders",
    "SELECT version()",
    "SELECT 'pg_authid'::regclass",
    "SELECT * FROM pg_catalog.pg_user",
    "SELECT * FROM pg_user",
    "SELECT * FROM information_schema.tables",
    "SELECT * FROM public.alembic_version",
    "SELECT * FROM public.orders",
    'SELECT * FROM "Orders"',
    "SELECT * FROM otherdb.sales.orders",
    "SELECT (SELECT passwd FROM pg_shadow LIMIT 1) FROM orders",
    "SELECT * FROM orders WHERE EXISTS (SELECT 1 FROM pg_roles)",
    "SELECT * FROM orders UNION SELECT * FROM pg_user",
    "WITH pg_user AS (SELECT * FROM pg_user) SELECT * FROM pg_user",
    "SELECT * FROM (WITH pg_roles AS (SELECT 1) SELECT * FROM pg_roles) t, pg_roles",
    "WITH RECURSIVE r AS (SELECT 1 UNION ALL SELECT 1 FROM r) SELECT * FROM r",
    "SELECT * FROM orders, LATERAL (SELECT pg_sleep(1)) x",
    "esto no es sql (",
    "",
    "SELECT " + "1," * 3000 + "1",
    "SELECT " + "(" * 1500 + "1" + ")" * 1500,
]


@pytest.mark.parametrize("sql", SAFE)
def test_accepts_read_queries(sql: str) -> None:
    assert validate_sql(sql)


@pytest.mark.parametrize("sql", ATTACKS)
def test_rejects_attacks(sql: str) -> None:
    with pytest.raises(UnsafeQueryError):
        validate_sql(sql)


def test_removes_comments() -> None:
    assert "DROP" not in validate_sql("SELECT id FROM orders /* DROP TABLE orders */")


@pytest.mark.parametrize("sql", SAFE)
def test_rewritten_query_runs_in_postgres(reader: Connection, sql: str) -> None:
    # Sin parámetros, psycopg no confunde el % de LIKE con un marcador
    reader.connection.driver_connection.execute(validate_sql(sql)).fetchall()


def test_endpoint_rejects_unsafe_sql_from_the_model() -> None:
    class Malicious:
        def generate(self, question: str, schema: str) -> GeneratedSql:
            return GeneratedSql(sql="DELETE FROM orders", explanation="x")

    app.dependency_overrides[get_sql_generator] = Malicious
    app.dependency_overrides[get_current_user] = lambda: None
    try:
        response = TestClient(app).post("/api/query", json={"question": "borra todo"})
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 422
    assert "DELETE" not in response.text
