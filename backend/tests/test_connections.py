from collections.abc import Iterator
from dataclasses import dataclass
from socket import gethostbyname
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, delete, select

from app.ai.factory import get_sql_generator
from app.ai.provider import GeneratedSql
from app.api.dependencies import get_current_user, get_rate_limiter
from app.core.config import get_settings
from app.core.database import get_engine
from app.main import app
from app.models.connection import DatabaseConnection
from app.models.user import User
from app.repositories.users import UserRepository
from tests.conftest import NoLimit

PASSWORD = "clave-externa-de-prueba"


@dataclass
class External:
    database: str
    reader: str
    admin: psycopg.Connection


class Generator:
    sql = 'SELECT title FROM "Books" ORDER BY id'
    schema = ""

    def generate(self, question: str, schema: str, dialect: str = "") -> GeneratedSql:
        Generator.schema = schema
        return GeneratedSql(sql=self.sql, explanation="x")


def admin_connection(database: str) -> psycopg.Connection:
    settings = get_settings()
    return psycopg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        user=settings.postgres_user,
        password=settings.postgres_password.get_secret_value(),
        dbname=database,
        autocommit=True,
    )


@pytest.fixture
def external(reader: Connection) -> Iterator[External]:
    suffix = uuid4().hex[:10]
    database, role = f"ext_{suffix}", f"ext_reader_{suffix}"
    internal = get_settings().postgres_db
    with admin_connection(internal) as server:
        server.execute(f"CREATE DATABASE {database}")
        server.execute(f"CREATE ROLE {role} LOGIN PASSWORD '{PASSWORD}'")
    admin = admin_connection(database)
    admin.execute(
        "CREATE TABLE authors (id int PRIMARY KEY, name text);"
        'CREATE TABLE "Books" (id int PRIMARY KEY, title text, '
        "author_id int REFERENCES authors);"
        "CREATE TABLE secrets (token text);"
        "INSERT INTO authors VALUES (1, 'dato-privado');"
        "INSERT INTO \"Books\" VALUES (1, 'Uno', 1);"
        "CREATE FUNCTION peek(\"Books\") RETURNS int LANGUAGE sql AS 'SELECT 1';"
        f'GRANT SELECT ON authors, "Books" TO {role};'
    )
    yield External(database, role, admin)
    admin.close()
    with admin_connection(internal) as server:
        server.execute(f"DROP DATABASE {database} WITH (FORCE)")
        server.execute(f"DROP ROLE {role}")


@pytest.fixture
def users(reader: Connection) -> Iterator[list[User]]:
    repository = UserRepository(get_engine())
    created = [repository.create(f"test_{uuid4().hex[:12]}", "hash") for _ in range(2)]
    app.dependency_overrides[get_rate_limiter] = NoLimit
    app.dependency_overrides[get_sql_generator] = Generator
    yield created
    app.dependency_overrides.clear()
    with get_engine().begin() as connection:
        connection.execute(delete(User).where(User.id.in_([user.id for user in created])))


def act_as(user: User) -> TestClient:
    app.dependency_overrides[get_current_user] = lambda: user
    return TestClient(app)


def body(external: External, **changes: object) -> dict:
    settings = get_settings()
    return {
        "name": "libros",
        "host": settings.postgres_host,
        "port": settings.postgres_port,
        "database": external.database,
        "username": external.reader,
        "password": PASSWORD,
    } | changes


def test_saves_encrypted_and_never_returns_the_password(
    external: External, users: list[User]
) -> None:
    client = act_as(users[0])
    tested = client.post("/api/connections/test", json=body(external))
    assert sorted(tested.json()["tables"]) == ["Books", "authors"]
    created = client.post("/api/connections", json=body(external))
    assert created.status_code == 201
    assert PASSWORD not in created.text + client.get("/api/connections").text
    assert "password" not in created.json()
    with get_engine().connect() as connection:
        query = select(DatabaseConnection.password_encrypted).where(
            DatabaseConnection.id == created.json()["id"]
        )
        assert PASSWORD not in connection.scalar(query)
    assert client.post("/api/connections", json=body(external)).status_code == 409


@pytest.mark.parametrize("changes", [{"port": 0}, {"host": "/tmp"}, {"name": ""}])
def test_validation_errors_do_not_echo_the_password(users: list[User], changes: dict) -> None:
    data = {"name": "a", "host": "h", "database": "d", "username": "u", "password": PASSWORD}
    response = act_as(users[0]).post("/api/connections", json=data | changes)
    assert response.status_code == 422
    assert PASSWORD not in response.text
    # Falta un campo: el error por defecto devolvería el cuerpo completo
    del data["host"]
    assert PASSWORD not in act_as(users[0]).post("/api/connections", json=data).text


def test_queries_the_chosen_database(external: External, users: list[User]) -> None:
    client = act_as(users[0])
    connection = client.post("/api/connections", json=body(external)).json()["id"]
    question = {"question": "qué libros hay", "connection_id": connection}
    answer = client.post("/api/query", json=question)
    assert answer.json()["rows"] == [["Uno"]]
    assert '"Books"(id integer, title text, author_id integer -> authors.id)' in Generator.schema
    for hidden in ("secrets", "dato-privado", PASSWORD, external.reader, "orders"):
        assert hidden not in Generator.schema

    conversation = answer.json()["conversation_id"]
    assert client.get("/api/conversations").json() == []
    own = client.get(f"/api/conversations?connection_id={connection}").json()
    assert [item["id"] for item in own] == [conversation]
    mixed = {"question": "otra base", "conversation_id": conversation}
    assert client.post("/api/query", json=mixed).status_code == 409

    assert client.delete(f"/api/connections/{connection}").status_code == 204
    assert client.get(f"/api/conversations/{conversation}/messages").status_code == 404


def test_connections_are_private(external: External, users: list[User]) -> None:
    owner, other = users
    connection = act_as(owner).post("/api/connections", json=body(external)).json()["id"]
    client = act_as(other)
    assert client.get("/api/connections").json() == []
    assert client.delete(f"/api/connections/{connection}").status_code == 404
    question = {"question": "intrusión", "connection_id": connection}
    assert client.post("/api/query", json=question).status_code == 404


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM secrets",
        "SELECT * FROM pg_catalog.pg_user",
        "SELECT * FROM information_schema.tables",
        "SELECT * FROM orders",
        'SELECT b.peek FROM "Books" b',
        "SELECT pg_sleep(1)",
        'DELETE FROM "Books"',
        'SELECT * FROM sales."Books"',
        "SELECT * FROM books",
    ],
)
def test_rejects_attacks_on_an_external_database(
    external: External, users: list[User], sql: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = act_as(users[0])
    connection = client.post("/api/connections", json=body(external)).json()["id"]
    monkeypatch.setattr(Generator, "sql", sql)
    question = {"question": "ataque", "connection_id": connection}
    assert client.post("/api/query", json=question).status_code == 422


@pytest.mark.parametrize(
    "grant",
    [
        "ALTER ROLE {role} SUPERUSER",
        "ALTER ROLE {role} CREATEDB",
        "GRANT INSERT ON authors TO {role}",
        "GRANT UPDATE (name) ON authors TO {role}",
        "GRANT DELETE ON secrets TO PUBLIC",
        "GRANT CREATE ON SCHEMA public TO {role}",
        "GRANT CREATE ON DATABASE {database} TO {role}",
        "GRANT pg_write_all_data TO {role}",
        "ALTER TABLE secrets OWNER TO {role}",
        "CREATE SEQUENCE s; GRANT USAGE ON SEQUENCE s TO {role}",
    ],
)
def test_rejects_users_that_can_write(external: External, users: list[User], grant: str) -> None:
    client = act_as(users[0])
    connection = client.post("/api/connections", json=body(external)).json()["id"]
    external.admin.execute(grant.format(role=external.reader, database=external.database))
    response = client.post("/api/connections/test", json=body(external))
    assert response.status_code == 422
    assert "solo lectura" in response.json()["detail"]
    # Los permisos ganados después de guardar también bloquean las preguntas
    question = {"question": "libros", "connection_id": connection}
    assert client.post("/api/query", json=question).status_code == 422
    external.admin.execute(f"REASSIGN OWNED BY {external.reader} TO CURRENT_USER")
    external.admin.execute(f"DROP OWNED BY {external.reader}")


@pytest.mark.parametrize("by_ip", [False, True])
def test_rejects_the_internal_database(external: External, users: list[User], by_ip: bool) -> None:
    settings = get_settings()
    host = gethostbyname(settings.postgres_host) if by_ip else settings.postgres_host
    data = body(
        external,
        host=host,
        database=settings.postgres_db,
        username=settings.readonly_db_user,
        password=settings.readonly_db_password.get_secret_value(),
    )
    response = act_as(users[0]).post("/api/connections", json=data)
    assert response.status_code == 422
    assert "base interna" in response.json()["detail"]


def test_connection_failures_are_generic(external: External, users: list[User]) -> None:
    response = act_as(users[0]).post(
        "/api/connections/test", json=body(external, password="incorrecta")
    )
    assert response.status_code == 422
    assert external.reader not in response.text
