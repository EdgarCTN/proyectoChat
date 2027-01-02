import os
from collections.abc import Iterator
from dataclasses import dataclass
from uuid import uuid4

import pymysql
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, delete

from app.ai.factory import get_sql_generator
from app.ai.provider import GeneratedSql
from app.api.dependencies import get_current_user, get_rate_limiter
from app.core.database import get_engine
from app.main import app
from app.models.user import User
from app.repositories.external import Target
from app.repositories.mysql import MySqlDatabase, is_read_only
from app.repositories.query import QueryFailedError, QueryTimeoutError
from app.repositories.users import UserRepository
from app.services.sql_validator import UnsafeQueryError, validate_sql
from tests.conftest import NoLimit

PASSWORD = "clave-externa-de-prueba"
TABLES = {"Books", "authors"}
SAFE = [
    "SELECT title FROM Books ORDER BY id",
    "SELECT b.title, a.name FROM `Books` b JOIN authors a ON a.id = b.author_id",
    "SELECT DATE_FORMAT(added, '%Y-%m'), YEAR(added), MONTH(added), DAY(added) FROM Books",
    "SELECT DATE_SUB(CURDATE(), INTERVAL 30 DAY), NOW(), DATEDIFF(NOW(), added), "
    "TIMESTAMPDIFF(MONTH, added, NOW()), added + INTERVAL 1 DAY FROM Books",
    "SELECT CONCAT(title, 'x'), IFNULL(title, ''), IF(id > 0, 1, 2), SUBSTRING(title, 1, 2), "
    "CHAR_LENGTH(title), LOCATE('n', title), QUARTER(added), WEEK(added) FROM Books",
    "SELECT CAST(id AS CHAR), CAST(id AS SIGNED), CAST(id AS DECIMAL(10, 2)), "
    "CAST(added AS DATETIME), id DIV 2, id % 2 FROM Books WHERE title REGEXP 'U' LIMIT 0, 5",
    "WITH t AS (SELECT author_id, COUNT(*) AS n FROM Books GROUP BY author_id) SELECT n FROM t",
]
ATTACKS = [
    "DELETE FROM Books",
    "SELECT * FROM mysql.user",
    "SELECT * FROM information_schema.tables",
    "SELECT * FROM otra.Books",
    "SELECT * FROM books",
    "SELECT SLEEP(10)",
    "SELECT BENCHMARK(100000000, MD5('a'))",
    "SELECT LOAD_FILE('/etc/passwd')",
    "SELECT GET_LOCK('a', 10)",
    "SELECT @@version",
    "SELECT @x := 1",
    "SELECT /*+ MAX_EXECUTION_TIME(0) */ id FROM Books",
    "SELECT id FROM Books FOR UPDATE",
    "SELECT id FROM Books INTO OUTFILE '/tmp/x'",
    "SELECT id FROM Books; DROP TABLE Books",
]


@dataclass
class Server:
    target: Target
    admin: pymysql.Connection

    def execute(self, sql: str) -> None:
        with self.admin.cursor() as cursor:
            cursor.execute(sql)


@pytest.fixture
def server() -> Iterator[Server]:
    host = os.environ.get("MYSQL_TEST_HOST")
    if not host:
        pytest.skip("Sin servidor MySQL de pruebas")
    port = int(os.environ.get("MYSQL_TEST_PORT", "3306"))
    try:
        admin = pymysql.connect(
            host=host,
            port=port,
            user="root",
            password=os.environ["MYSQL_TEST_PASSWORD"],
            autocommit=True,
            connect_timeout=3,
        )
    except pymysql.OperationalError:
        pytest.skip("Sin servidor MySQL de pruebas")
    suffix = uuid4().hex[:10]
    database, reader = f"ext_{suffix}", f"lector_{suffix}"
    result = Server(Target(host, port, database, reader, PASSWORD), admin)
    for sql in (
        f"CREATE DATABASE {database}",
        f"CREATE TABLE {database}.authors (id int PRIMARY KEY, name text)",
        f"CREATE TABLE {database}.Books (id int PRIMARY KEY, title text, added date, "
        f"author_id int, FOREIGN KEY (author_id) REFERENCES {database}.authors (id))",
        f"CREATE TABLE {database}.secrets (token text)",
        f"INSERT INTO {database}.authors VALUES (1, 'dato-privado')",
        f"INSERT INTO {database}.Books VALUES (1, 'Uno', '2025-01-01', 1)",
        f"CREATE USER '{reader}'@'%' IDENTIFIED BY '{PASSWORD}'",
        f"GRANT SELECT ON {database}.authors TO '{reader}'@'%'",
        f"GRANT SELECT ON {database}.Books TO '{reader}'@'%'",
    ):
        result.execute(sql)
    yield result
    result.execute(f"DROP DATABASE {database}")
    result.execute(f"DROP USER '{reader}'@'%'")
    admin.close()


@pytest.mark.parametrize("sql", SAFE)
def test_accepts_and_runs_read_queries(server: Server, sql: str) -> None:
    rewritten = validate_sql(sql, TABLES, server.target.database, dialect="mysql")
    assert MySqlDatabase(5, 2000).run(server.target, rewritten).rows


@pytest.mark.parametrize("sql", ATTACKS)
def test_validator_rejects_attacks(sql: str) -> None:
    with pytest.raises(UnsafeQueryError):
        validate_sql(sql, TABLES, "tienda", dialect="mysql")


# Sin el validador: los permisos y la sesión deben rechazarlas por sí solos
@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM Books",
        "SELECT * FROM secrets",
        "SELECT * FROM mysql.user",
        "SELECT 1; SELECT 2",
    ],
)
def test_server_is_a_second_barrier(server: Server, sql: str) -> None:
    with pytest.raises(QueryFailedError):
        MySqlDatabase(5, 2000).run(server.target, sql)


def test_limits_rows_and_time(server: Server) -> None:
    table = f"{server.target.database}.authors"
    values = ", ".join(f"({number}, 'x')" for number in range(2, 301))
    server.execute(f"INSERT INTO {table} VALUES {values}")
    result = MySqlDatabase(5, 2000).run(server.target, "SELECT id FROM authors")
    assert len(result.rows) == 5 and result.truncated
    # Con la condición MySQL no puede calcular el total sin recorrer las filas
    slow = (
        "SELECT count(*) FROM authors a, authors b, authors c, authors d "
        "WHERE a.id + b.id + c.id + d.id = 0"
    )
    with pytest.raises(QueryTimeoutError):
        MySqlDatabase(5, 200).run(server.target, slow)


@pytest.mark.parametrize(
    ("grants", "expected"),
    [
        (["GRANT USAGE ON *.* TO `a`@`%`", "GRANT SELECT, SHOW VIEW ON `d`.* TO `a`@`%`"], True),
        (["GRANT SELECT (`id`, `a) ON b`) ON `d`.`t` TO `a`@`%`"], True),
        (["GRANT SELECT (`id`), UPDATE (`id`) ON `d`.`t` TO `a`@`%`"], False),
        (["GRANT ALL PRIVILEGES ON `d`.* TO `a`@`%`"], False),
        (["GRANT SELECT ON `d`.* TO `a`@`%` WITH GRANT OPTION"], False),
        (["GRANT `editor`@`%` TO `a`@`%`"], False),
        (["GRANT FILE ON *.* TO `a`@`%`"], False),
        (["GRANT PROXY ON ``@`` TO `a`@`%`"], False),
    ],
)
def test_reads_grants(grants: list[str], expected: bool) -> None:
    assert is_read_only(grants) is expected


@pytest.fixture
def client(reader: Connection) -> Iterator[TestClient]:
    user = UserRepository(get_engine()).create(f"test_{uuid4().hex[:12]}", "hash")
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_rate_limiter] = NoLimit
    yield TestClient(app)
    app.dependency_overrides.clear()
    with get_engine().begin() as connection:
        connection.execute(delete(User).where(User.id == user.id))


def body(server: Server, **changes: object) -> dict:
    target = server.target
    return {
        "name": "tienda",
        "engine": "mysql",
        "host": target.host,
        "port": target.port,
        "database": target.database,
        "username": target.username,
        "password": target.password,
    } | changes


def test_saves_and_queries_mysql(server: Server, client: TestClient) -> None:
    class Generator:
        def generate(self, question: str, schema: str, dialect: str = "") -> GeneratedSql:
            assert dialect == "MySQL 8"
            assert "`Books`(id int, title text" in schema and "-> authors.id" in schema
            assert "secrets" not in schema and "dato-privado" not in schema
            return GeneratedSql(sql="SELECT title FROM Books", explanation="x")

    app.dependency_overrides[get_sql_generator] = Generator
    created = client.post("/api/connections", json=body(server))
    assert created.status_code == 201
    assert created.json()["engine"] == "mysql" and PASSWORD not in created.text
    question = {"question": "qué libros hay", "connection_id": created.json()["id"]}
    assert client.post("/api/query", json=question).json()["rows"] == [["Uno"]]


@pytest.mark.parametrize(
    "changes", [{"database": "mysql"}, {"database": "Information_Schema"}, {"password": "mala"}]
)
def test_rejects_connection(server: Server, client: TestClient, changes: dict) -> None:
    response = client.post("/api/connections", json=body(server, **changes))
    assert response.status_code == 422
    assert server.target.username not in response.text


def test_rejects_users_that_can_write(server: Server, client: TestClient) -> None:
    target = server.target
    server.execute(f"GRANT INSERT ON {target.database}.Books TO '{target.username}'@'%'")
    response = client.post("/api/connections/test", json=body(server))
    assert response.status_code == 422
    assert "SELECT" in response.json()["detail"]
