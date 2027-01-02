"""Acceso a las bases MySQL 8 que guardan los usuarios."""

import logging
import re
from collections.abc import Iterator
from contextlib import contextmanager

import pymysql
from pymysql.cursors import SSCursor

from app.repositories.external import (
    MAX_COLUMNS,
    MAX_TABLES,
    ConnectionFailedError,
    ConnectionRejectedError,
    ExternalSchema,
    Target,
)
from app.repositories.query import (
    QueryFailedError,
    QueryResult,
    QueryTimeoutError,
    to_json_value,
)

logger = logging.getLogger(__name__)

SYSTEM_DATABASES = {"information_schema", "mysql", "performance_schema", "sys"}
READ_PRIVILEGES = {"USAGE", "SELECT", "SHOW VIEW"}
# ER_QUERY_TIMEOUT y ER_QUERY_INTERRUPTED
TIMEOUT_CODES = {3024, 1317}
GRANT = re.compile(r"GRANT (.+?) ON (.+?) TO ")
COLUMN_LIST = re.compile(r" \((?:`(?:[^`]|``)*`|[^)`])*\)")

COLUMNS = """
SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = DATABASE() ORDER BY TABLE_NAME, ORDINAL_POSITION LIMIT %s
"""

FOREIGN_KEYS = """
SELECT TABLE_NAME, COLUMN_NAME, REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME
FROM information_schema.KEY_COLUMN_USAGE
WHERE TABLE_SCHEMA = DATABASE() AND REFERENCED_TABLE_SCHEMA = DATABASE()
"""


def is_read_only(grants: list[str]) -> bool:
    """Acepta solo permisos de lectura conocidos. Ante una línea distinta, rechaza."""
    for line in grants:
        # Un REVOKE parcial solo quita permisos
        if line.startswith("REVOKE "):
            continue
        # Las listas de columnas pueden contener cualquier texto
        match = GRANT.match(COLUMN_LIST.sub("", line))
        # Sin ON es un rol, cuyos permisos no aparecen en la lista
        if match is None or line.endswith("WITH GRANT OPTION"):
            return False
        if not {item.strip() for item in match[1].split(",")} <= READ_PRIVILEGES:
            return False
    return True


class MySqlDatabase:
    def __init__(self, max_rows: int, timeout_ms: int) -> None:
        self.max_rows = max_rows
        self.timeout_ms = timeout_ms

    def read_schema(self, target: Target) -> ExternalSchema:
        with self._open(target) as driver, driver.cursor() as cursor:
            cursor.execute(COLUMNS, [MAX_COLUMNS + 1])
            columns = cursor.fetchall()
            cursor.execute(FOREIGN_KEYS)
            foreign_keys = cursor.fetchall()
        tables: dict[str, list[tuple[str, str]]] = {}
        for table, column, type_ in columns:
            tables.setdefault(table, []).append((column, type_))
        if not tables:
            raise ConnectionRejectedError("El usuario no puede leer ninguna tabla de esa base.")
        if len(tables) > MAX_TABLES or len(columns) > MAX_COLUMNS:
            raise ConnectionRejectedError(
                f"El esquema supera el límite de {MAX_TABLES} tablas o {MAX_COLUMNS} columnas. "
                "Da acceso al usuario de lectura solo a las tablas que necesites."
            )
        return ExternalSchema(
            tables=tables,
            foreign_keys=[key for key in foreign_keys if key[0] in tables and key[2] in tables],
            blocked_columns=frozenset(),
        )

    def run(self, target: Target, sql: str) -> QueryResult:
        with self._open(target) as driver:
            # Las filas llegan de a una, sin traer a memoria un resultado enorme
            cursor = driver.cursor(SSCursor)
            try:
                cursor.execute(sql)
                rows = cursor.fetchmany(self.max_rows + 1)
                columns = [column[0] for column in cursor.description or []]
            except pymysql.MySQLError as error:
                code = error.args[0] if error.args else None
                if code in TIMEOUT_CODES:
                    raise QueryTimeoutError from error
                raise QueryFailedError(code) from error
            finally:
                _discard_pending_rows(driver)
        return QueryResult(
            columns=columns,
            rows=[[to_json_value(value) for value in row] for row in rows[: self.max_rows]],
            truncated=len(rows) > self.max_rows,
        )

    @contextmanager
    def _open(self, target: Target) -> Iterator[pymysql.Connection]:
        """Abre una conexión de lectura con los permisos recién comprobados."""
        if target.database.lower() in SYSTEM_DATABASES:
            raise ConnectionRejectedError("No se permite usar bases del sistema de MySQL.")
        wait = self.timeout_ms / 1000 + 2
        try:
            driver = pymysql.connect(
                host=target.host,
                port=target.port,
                database=target.database,
                user=target.username,
                password=target.password,
                connect_timeout=3,
                read_timeout=wait,
                write_timeout=wait,
                charset="utf8mb4",
                local_infile=False,
            )
            try:
                with driver.cursor() as cursor:
                    # El validador supone estas reglas para leer comillas y barras invertidas
                    cursor.execute("SET SESSION sql_mode = 'ONLY_FULL_GROUP_BY'")
                    cursor.execute("SET SESSION max_execution_time = %s", [self.timeout_ms])
                    cursor.execute("SHOW GRANTS")
                    if not is_read_only([row[0] for row in cursor.fetchall()]):
                        raise ConnectionRejectedError(
                            "Ese usuario tiene más permisos que leer o usa roles. "
                            "Usa un usuario con solo SELECT."
                        )
                    cursor.execute("START TRANSACTION READ ONLY")
                yield driver
            finally:
                driver.close()
        except (pymysql.MySQLError, OSError, UnicodeError, RuntimeError, ValueError) as error:
            # El texto del driver puede revelar datos de la conexión: solo se anota el tipo
            logger.warning("Falló una base MySQL: %s", type(error).__name__)
            raise ConnectionFailedError from error


def _discard_pending_rows(driver: pymysql.Connection) -> None:
    # PyMySQL leería todas las filas restantes antes de soltar el cursor. La conexión se
    # cierra enseguida, así que se descartan. Usa atributos internos de la versión fijada.
    result = driver._result
    if result is not None and result.unbuffered_active:
        result.unbuffered_active = False
        result.connection = None
