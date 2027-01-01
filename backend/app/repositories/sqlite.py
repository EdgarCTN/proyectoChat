"""Archivos SQLite subidos por los usuarios. Se tratan como contenido no confiable."""

import logging
import math
import re
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

from app.repositories.external import (
    MAX_COLUMNS,
    MAX_TABLES,
    ConnectionRejectedError,
    ExternalSchema,
)
from app.repositories.query import (
    QueryFailedError,
    QueryResult,
    QueryTimeoutError,
    to_json_value,
)

logger = logging.getLogger(__name__)

HEADER = b"SQLite format 3\x00"
FILENAME = re.compile(r"[0-9a-f]{32}\.sqlite")
# Lo que no esté aquí lo rechaza el propio motor
FUNCTIONS = frozenset(
    "abs avg ceil ceiling coalesce concat count current_date current_timestamp date datetime "
    "dense_rank floor glob group_concat ifnull iif instr julianday lag lead length like lower "
    "ltrim max min nullif rank replace round row_number rtrim strftime substr substring sum "
    "total trim upper".split()
)


class FileTooLargeError(Exception):
    pass


class SqliteFiles:
    def __init__(self, directory: str, max_bytes: int, max_rows: int, timeout_ms: int) -> None:
        self.directory = Path(directory)
        self.max_bytes = max_bytes
        self.max_rows = max_rows
        self.timeout_ms = timeout_ms

    def save(self, source: BinaryIO) -> str:
        self.directory.mkdir(parents=True, exist_ok=True)
        # El nombre original nunca forma parte de la ruta
        filename = f"{uuid4().hex}.sqlite"
        path = self.directory / filename
        size = 0
        try:
            with path.open("xb") as target:
                while chunk := source.read(64 * 1024):
                    if size == 0 and not chunk.startswith(HEADER):
                        raise ConnectionRejectedError("El archivo no es una base SQLite.")
                    size += len(chunk)
                    if size > self.max_bytes:
                        raise FileTooLargeError
                    target.write(chunk)
            if size == 0:
                raise ConnectionRejectedError("El archivo está vacío.")
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return filename

    def delete(self, filename: str) -> None:
        self._path(filename).unlink(missing_ok=True)

    def read_schema(self, filename: str) -> ExternalSchema:
        try:
            with self._open(filename) as database:
                return self._read_schema(database)
        except (sqlite3.Error, UnicodeError) as error:
            logger.warning("No se pudo leer un archivo SQLite: %s", type(error).__name__)
            raise ConnectionRejectedError(
                "No se pudo leer el archivo. Puede estar dañado."
            ) from error

    def run(self, filename: str, sql: str, tables: frozenset[str]) -> QueryResult:
        allowed = {table.lower() for table in tables}

        def authorize(action: int, first: str | None, second: str | None, *_: object) -> int:
            if action == sqlite3.SQLITE_SELECT:
                return sqlite3.SQLITE_OK
            if action == sqlite3.SQLITE_READ and (first or "").lower() in allowed:
                return sqlite3.SQLITE_OK
            if action == sqlite3.SQLITE_FUNCTION and (second or "").lower() in FUNCTIONS:
                return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_DENY

        with self._open(filename) as database:
            database.set_authorizer(authorize)
            deadline = time.monotonic() + self.timeout_ms / 1000
            database.set_progress_handler(lambda: time.monotonic() > deadline, 1000)
            try:
                cursor = database.execute(sql)
                rows = cursor.fetchmany(self.max_rows + 1)
                columns = [column[0] for column in cursor.description or []]
            except sqlite3.Error as error:
                if time.monotonic() > deadline:
                    raise QueryTimeoutError from error
                raise QueryFailedError(type(error).__name__) from error
        return QueryResult(
            columns=columns,
            rows=[[_value(value) for value in row] for row in rows[: self.max_rows]],
            truncated=len(rows) > self.max_rows,
        )

    def _path(self, filename: str) -> Path:
        if not FILENAME.fullmatch(filename):
            raise ValueError("Nombre de archivo no válido")
        return self.directory / filename

    @contextmanager
    def _open(self, filename: str) -> Iterator[sqlite3.Connection]:
        path = self._path(filename)
        if not path.is_file():
            raise ConnectionRejectedError(
                "No se encontró el archivo guardado. Borra la conexión y súbelo de nuevo."
            )
        # immutable evita que SQLite cree archivos auxiliares junto a la base
        database = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro&immutable=1", uri=True)
        try:
            database.text_factory = lambda data: data.decode("utf-8", "replace")
            # Limita cadenas y blobs enormes, que el tiempo máximo no alcanza a cortar
            database.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1_000_000)
            database.execute("PRAGMA trusted_schema = OFF")
            database.execute("PRAGMA cell_size_check = ON")
            yield database
        finally:
            database.close()

    def _read_schema(self, database: sqlite3.Connection) -> ExternalSchema:
        # Las tablas virtuales y sus auxiliares quedan fuera
        names = sorted(
            row[1]
            for row in database.execute("PRAGMA table_list")
            if row[0] == "main" and row[2] in ("table", "view") and not row[1].startswith("sqlite_")
        )
        if len(names) > MAX_TABLES:
            raise _too_large()
        tables: dict[str, list[tuple[str, str]]] = {}
        keys: list[tuple[str, str, str, str]] = []
        total = 0
        for name in names:
            try:
                columns = database.execute(
                    "SELECT name, type FROM pragma_table_info(?)", [name]
                ).fetchall()
            except sqlite3.OperationalError:
                # Una vista que apunta a algo borrado no impide usar el resto
                continue
            total += len(columns)
            if total > MAX_COLUMNS:
                raise _too_large()
            tables[name] = columns
            query = 'SELECT "from", "table", "to" FROM pragma_foreign_key_list(?)'
            for source, table, target in database.execute(query, [name]):
                if target is not None:
                    keys.append((name, source, table, target))
        if not tables:
            raise ConnectionRejectedError("El archivo no tiene tablas.")
        return ExternalSchema(
            tables=tables,
            foreign_keys=[key for key in keys if key[2] in tables],
            blocked_columns=frozenset(),
        )


def _too_large() -> ConnectionRejectedError:
    return ConnectionRejectedError(
        f"El esquema supera el límite de {MAX_TABLES} tablas o {MAX_COLUMNS} columnas."
    )


def _value(value: object):
    if isinstance(value, bytes):
        return "(binario)"
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return to_json_value(value)
