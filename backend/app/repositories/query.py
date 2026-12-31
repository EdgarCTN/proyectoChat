import math
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import psycopg
from sqlalchemy import Engine

from app.models.sales import SCHEMA

Value = str | int | float | bool | None


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[list[Value]]
    truncated: bool


class QueryTimeoutError(Exception):
    pass


class QueryFailedError(Exception):
    pass


def to_json_value(value: object) -> Value:
    if isinstance(value, Decimal):
        # Los gráficos necesitan números, y NaN o infinito no existen en JSON
        number = float(value)
        return number if math.isfinite(number) else None
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if value is None or isinstance(value, str | int):
        return value
    return value.isoformat() if isinstance(value, date) else str(value)


class QueryRepository:
    def __init__(self, engine: Engine, max_rows: int, timeout_ms: int) -> None:
        self.engine = engine
        self.max_rows = max_rows
        self.timeout_ms = timeout_ms

    def run(self, sql: str) -> QueryResult:
        connection = self.engine.raw_connection()
        try:
            driver = connection.driver_connection
            driver.execute("SET TRANSACTION READ ONLY")
            # Se fijan en cada consulta porque no se debe confiar en el estado de la sesión
            driver.execute(
                "SELECT set_config('statement_timeout', %s, true), "
                "set_config('search_path', %s, true)",
                [str(self.timeout_ms), SCHEMA],
            )
            # El cursor en el servidor evita traer a memoria un resultado enorme
            with driver.cursor(name="query_result") as cursor:
                cursor.execute(sql)
                rows = cursor.fetchmany(self.max_rows + 1)
                columns = [column.name for column in cursor.description or []]
        except psycopg.errors.QueryCanceled as error:
            raise QueryTimeoutError from error
        except psycopg.OperationalError:
            raise
        except psycopg.Error as error:
            raise QueryFailedError(error.sqlstate) from error
        finally:
            connection.rollback()
            connection.close()
        return QueryResult(
            columns=columns,
            rows=[[to_json_value(value) for value in row] for row in rows[: self.max_rows]],
            truncated=len(rows) > self.max_rows,
        )
