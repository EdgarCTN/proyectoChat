"""Acceso a las bases PostgreSQL que guardan los usuarios."""

import logging
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass

import psycopg

from app.repositories.query import (
    QueryResult,
    QueryTimeoutError,
    execute_read,
    start_read_only,
)

logger = logging.getLogger(__name__)

SCHEMA = "public"
MAX_TABLES = 40
MAX_COLUMNS = 400

# Se revisan todos los roles a los que puede cambiar, no solo los permisos heredados
CAN_WRITE = """
WITH roles AS (
    SELECT * FROM pg_catalog.pg_roles WHERE pg_has_role(current_user, oid, 'MEMBER')
), namespaces AS (
    SELECT * FROM pg_catalog.pg_namespace
    WHERE nspname <> 'information_schema' AND nspname !~ '^pg_'
), relations AS (
    SELECT c.oid, c.relkind, c.relowner FROM pg_catalog.pg_class c
    JOIN namespaces n ON n.oid = c.relnamespace
    WHERE c.relkind IN ('r', 'p', 'v', 'm', 'f', 'S')
)
SELECT
    EXISTS (
        SELECT 1 FROM roles WHERE rolsuper OR rolcreaterole OR rolcreatedb OR rolreplication
        OR rolname IN ('pg_write_all_data', 'pg_read_server_files',
                       'pg_write_server_files', 'pg_execute_server_program')
    )
    OR EXISTS (
        SELECT 1 FROM roles r WHERE has_database_privilege(r.oid, current_database(), 'CREATE')
    )
    OR EXISTS (
        SELECT 1 FROM roles r, namespaces n
        WHERE has_schema_privilege(r.oid, n.oid, 'CREATE')
    )
    OR EXISTS (SELECT 1 FROM relations c JOIN roles r ON r.oid = c.relowner)
    OR EXISTS (
        SELECT 1 FROM roles r, relations c
        WHERE CASE WHEN c.relkind = 'S'
            THEN has_sequence_privilege(r.oid, c.oid, 'USAGE, UPDATE')
            ELSE has_table_privilege(r.oid, c.oid, 'INSERT, UPDATE, DELETE, TRUNCATE, TRIGGER')
                OR has_any_column_privilege(r.oid, c.oid, 'INSERT, UPDATE')
        END
    )
"""

IDENTITY = "SELECT system_identifier, current_database() FROM pg_catalog.pg_control_system()"

# Se omiten particiones, tablas foráneas y nombres pg_, que chocarían con el catálogo
COLUMNS = """
SELECT c.relname, a.attname, format_type(a.atttypid, a.atttypmod)
FROM pg_catalog.pg_class c
JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
JOIN pg_catalog.pg_attribute a ON a.attrelid = c.oid
WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p', 'v', 'm')
    AND NOT c.relispartition AND c.relname !~ '^pg_'
    AND a.attnum > 0 AND NOT a.attisdropped
    AND has_column_privilege(c.oid, a.attnum, 'SELECT')
ORDER BY c.relname, a.attnum
LIMIT %s
"""

FOREIGN_KEYS = """
SELECT c.relname, a.attname, f.relname, fa.attname
FROM pg_catalog.pg_constraint k
JOIN pg_catalog.pg_class c ON c.oid = k.conrelid
JOIN pg_catalog.pg_class f ON f.oid = k.confrelid
JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace AND n.nspname = 'public'
JOIN pg_catalog.pg_namespace fn ON fn.oid = f.relnamespace AND fn.nspname = 'public'
CROSS JOIN LATERAL unnest(k.conkey, k.confkey) AS pair(source, target)
JOIN pg_catalog.pg_attribute a ON a.attrelid = c.oid AND a.attnum = pair.source
JOIN pg_catalog.pg_attribute fa ON fa.attrelid = f.oid AND fa.attnum = pair.target
WHERE k.contype = 'f'
"""

# PostgreSQL permite llamar como tabla.funcion a las que reciben una fila
ROW_FUNCTIONS = """
SELECT p.proname FROM pg_catalog.pg_proc p
JOIN pg_catalog.pg_type t ON t.oid = p.proargtypes[0]
JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace
WHERE n.nspname = 'public' AND p.pronargs >= 1 AND t.typtype IN ('c', 'p')
"""


@dataclass(frozen=True)
class Target:
    host: str
    port: int
    database: str
    username: str
    password: str


@dataclass(frozen=True)
class ExternalSchema:
    # Por tabla: pares (columna, tipo)
    tables: dict[str, list[tuple[str, str]]]
    foreign_keys: list[tuple[str, str, str, str]]
    blocked_columns: frozenset[str]


class ConnectionFailedError(Exception):
    pass


class ConnectionRejectedError(Exception):
    """El mensaje se muestra al usuario, así que nunca incluye datos del driver."""


class ExternalDatabase:
    def __init__(
        self, internal_identity: Callable[[], tuple], max_rows: int, timeout_ms: int
    ) -> None:
        self.internal_identity = internal_identity
        self.max_rows = max_rows
        self.timeout_ms = timeout_ms

    def read_schema(self, target: Target) -> ExternalSchema:
        with self._open(target) as driver:
            start_read_only(driver, SCHEMA, self.timeout_ms)
            columns = driver.execute(COLUMNS, [MAX_COLUMNS + 1]).fetchall()
            foreign_keys = driver.execute(FOREIGN_KEYS).fetchall()
            blocked = driver.execute(ROW_FUNCTIONS).fetchall()
        tables: dict[str, list[tuple[str, str]]] = {}
        for table, column, type_ in columns:
            tables.setdefault(table, []).append((column, type_))
        if not tables:
            raise ConnectionRejectedError(
                "El usuario no puede leer ninguna tabla del esquema public."
            )
        if len(tables) > MAX_TABLES or len(columns) > MAX_COLUMNS:
            raise ConnectionRejectedError(
                f"El esquema supera el límite de {MAX_TABLES} tablas o {MAX_COLUMNS} columnas. "
                "Da acceso al usuario de lectura solo a las tablas que necesites."
            )
        return ExternalSchema(
            tables=tables,
            foreign_keys=[key for key in foreign_keys if key[0] in tables and key[2] in tables],
            blocked_columns=frozenset(row[0] for row in blocked),
        )

    def run(self, target: Target, sql: str) -> QueryResult:
        with self._open(target) as driver:
            return execute_read(driver, sql, SCHEMA, self.max_rows, self.timeout_ms)

    @contextmanager
    def _open(self, target: Target) -> Iterator[psycopg.Connection]:
        """Abre una conexión ya comprobada. Los permisos pueden cambiar después de guardarla."""
        try:
            with psycopg.connect(
                host=target.host,
                port=target.port,
                dbname=target.database,
                user=target.username,
                password=target.password,
                connect_timeout=3,
                client_encoding="utf8",
            ) as driver:
                self._check(driver)
                driver.rollback()
                try:
                    yield driver
                finally:
                    driver.rollback()
        except psycopg.errors.QueryCanceled as error:
            raise QueryTimeoutError from error
        except (psycopg.Error, UnicodeError) as error:
            # El texto del driver puede revelar datos de la conexión: solo se anota el tipo
            logger.warning("Falló una base externa: %s", type(error).__name__)
            raise ConnectionFailedError from error

    def _check(self, driver: psycopg.Connection) -> None:
        start_read_only(driver, SCHEMA, self.timeout_ms)
        # Se compara el servidor real, así que un alias o una IP no sirven para saltárselo
        if driver.execute(IDENTITY).fetchone() == self.internal_identity():
            raise ConnectionRejectedError(
                "No se permite conectar con la base interna de la aplicación."
            )
        if driver.execute(CAN_WRITE).fetchone()[0]:
            raise ConnectionRejectedError(
                "Ese usuario puede escribir o crear objetos. Usa un usuario de solo lectura."
            )
