import sqlite3
from collections.abc import Iterator
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, delete

from app.ai.factory import get_sql_generator
from app.ai.provider import GeneratedSql
from app.api.dependencies import get_current_user, get_rate_limiter
from app.core.config import get_settings
from app.core.database import get_engine
from app.main import app
from app.models.user import User
from app.repositories.query import QueryFailedError, QueryTimeoutError
from app.repositories.sqlite import SqliteFiles
from app.repositories.users import UserRepository
from app.services.sql_validator import UnsafeQueryError, validate_sql
from tests.conftest import NoLimit

TABLES = frozenset({"books", "authors"})
SAFE = [
    "SELECT title FROM Books ORDER BY id",
    'SELECT b.title, a.name FROM "Books" b JOIN authors a ON a.id = b.author_id',
    "SELECT strftime('%Y-%m', added), date('now', '-30 days'), julianday(added) FROM books",
    "SELECT substr(title, 1, 2), instr(title, 'n'), ifnull(title, ''), total(id) FROM books",
    "SELECT group_concat(title, ', '), count(*), round(avg(id) / 2.0, 1) FROM main.books",
    "WITH t AS (SELECT id FROM books) SELECT CAST(id AS TEXT) FROM t WHERE id > 0 LIMIT 5",
]
ATTACKS = [
    "DELETE FROM books",
    "DROP TABLE books",
    "ATTACH DATABASE 'x' AS y",
    "PRAGMA table_info(books)",
    "SELECT * FROM sqlite_master",
    "SELECT * FROM sqlite_schema",
    "SELECT * FROM pragma_table_info('books')",
    "SELECT * FROM temp.books",
    "SELECT load_extension('x')",
    "SELECT randomblob(1000000000)",
    "SELECT zeroblob(1000000000)",
    "SELECT printf('%.1000000000c', 'x')",
    "SELECT sqlite_version()",
    "SELECT * FROM books; DELETE FROM books",
    "WITH RECURSIVE r AS (SELECT 1 UNION ALL SELECT 1 FROM r) SELECT * FROM r",
]


def build(path: Path, script: str = "") -> bytes:
    database = sqlite3.connect(path)
    database.executescript(
        "CREATE TABLE authors (id INTEGER PRIMARY KEY, name TEXT);"
        "CREATE TABLE Books (id INTEGER PRIMARY KEY, title TEXT, added TEXT, "
        "author_id INTEGER REFERENCES authors(id));"
        "INSERT INTO authors VALUES (1, 'dato-privado');"
        "INSERT INTO Books VALUES (1, 'Uno', '2025-01-01', 1);" + script
    )
    database.close()
    return path.read_bytes()


@pytest.fixture
def files(tmp_path: Path) -> SqliteFiles:
    return SqliteFiles(str(tmp_path / "saved"), max_bytes=100_000, max_rows=5, timeout_ms=200)


@pytest.fixture
def stored(files: SqliteFiles, tmp_path: Path) -> str:
    return files.save(BytesIO(build(tmp_path / "source.db")))


@pytest.mark.parametrize("sql", SAFE)
def test_accepts_and_runs_read_queries(files: SqliteFiles, stored: str, sql: str) -> None:
    rewritten = validate_sql(sql, TABLES, "main", dialect="sqlite")
    assert files.run(stored, rewritten, TABLES).columns


@pytest.mark.parametrize("sql", ATTACKS)
def test_validator_rejects_attacks(sql: str) -> None:
    with pytest.raises(UnsafeQueryError):
        validate_sql(sql, TABLES, "main", dialect="sqlite")


# Sin el validador: el motor debe rechazarlas por sí solo
@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM books",
        "CREATE TABLE x (a)",
        "ATTACH DATABASE ':memory:' AS y",
        "PRAGMA table_info(books)",
        "SELECT * FROM sqlite_master",
        "SELECT * FROM pragma_table_info('books')",
        "SELECT randomblob(10)",
    ],
)
def test_authorizer_is_a_second_barrier(files: SqliteFiles, stored: str, sql: str) -> None:
    with pytest.raises(QueryFailedError):
        files.run(stored, sql, TABLES)


def test_limits_rows_and_time(files: SqliteFiles, tmp_path: Path) -> None:
    rows = "INSERT INTO authors (name) VALUES ('x');" * 300
    stored = files.save(BytesIO(build(tmp_path / "big.db", rows)))
    result = files.run(stored, "SELECT id FROM authors", TABLES)
    assert len(result.rows) == 5 and result.truncated
    slow = "SELECT count(*) FROM authors a, authors b, authors c, authors d"
    with pytest.raises(QueryTimeoutError):
        files.run(stored, slow, TABLES)


@pytest.fixture
def client(
    reader: Connection, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    monkeypatch.setattr(get_settings(), "sqlite_dir", str(tmp_path / "saved"))
    monkeypatch.setattr(get_settings(), "sqlite_max_bytes", 100_000)
    user = UserRepository(get_engine()).create(f"test_{uuid4().hex[:12]}", "hash")
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_rate_limiter] = NoLimit
    yield TestClient(app)
    app.dependency_overrides.clear()
    with get_engine().begin() as connection:
        connection.execute(delete(User).where(User.id == user.id))


def upload(client: TestClient, content: bytes, filename: str = "libros.db", name: str = "libros"):
    return client.post(
        "/api/connections/sqlite", data={"name": name}, files={"file": (filename, content)}
    )


def saved_files(tmp_path: Path) -> list[Path]:
    return list((tmp_path / "saved").glob("*"))


def test_uploads_queries_and_deletes(client: TestClient, tmp_path: Path) -> None:
    class Generator:
        def generate(self, question: str, schema: str, dialect: str = "") -> GeneratedSql:
            assert dialect == "SQLite"
            assert '"Books"(id INTEGER, title TEXT' in schema
            assert "-> authors.id" in schema and "dato-privado" not in schema
            return GeneratedSql(sql="SELECT title FROM Books", explanation="x")

    app.dependency_overrides[get_sql_generator] = Generator
    created = upload(client, build(tmp_path / "source.db"), "../../mi libro.db")
    assert created.status_code == 201
    assert created.json()["engine"] == "sqlite"
    [stored] = saved_files(tmp_path)
    assert "libro" not in stored.name

    connection = created.json()["id"]
    question = {"question": "qué libros hay", "connection_id": connection}
    assert client.post("/api/query", json=question).json()["rows"] == [["Uno"]]
    assert client.delete(f"/api/connections/{connection}").status_code == 204
    assert saved_files(tmp_path) == []


@pytest.mark.parametrize(
    ("content", "filename", "status"),
    [
        (b"DROP TABLE x;", "datos.db", 422),
        (b"SQLite format 3\x00" + b"x" * 500, "roto.db", 422),
        (b"", "vacio.db", 422),
        (b"SQLite format 3\x00", "volcado.sql", 422),
        (b"SQLite format 3\x00" + b"x" * 150_000, "grande.db", 413),
        (b"SQLite format 3\x00" + b"x" * 300_000, "enorme.db", 413),
    ],
)
def test_rejects_bad_files(
    client: TestClient, tmp_path: Path, content: bytes, filename: str, status: int
) -> None:
    assert upload(client, content, filename).status_code == status
    assert saved_files(tmp_path) == []


def test_repeated_name_leaves_no_file(client: TestClient, tmp_path: Path) -> None:
    content = build(tmp_path / "source.db")
    assert upload(client, content).status_code == 201
    assert upload(client, content).status_code == 409
    assert len(saved_files(tmp_path)) == 1
