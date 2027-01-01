from collections.abc import Collection

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

from app.models import Base
from app.models.sales import SCHEMA

MAX_LENGTH = 4000
TABLES = {table.name for table in Base.metadata.sorted_tables if table.schema == SCHEMA}

# Lista de permitidos: lo que no esté aquí se rechaza, aunque nadie haya pensado en ello
CLAUSES = (
    exp.Select,
    exp.Union,
    exp.Intersect,
    exp.Except,
    exp.With,
    exp.CTE,
    exp.Subquery,
    exp.From,
    exp.Join,
    exp.Where,
    exp.Group,
    exp.Having,
    exp.Order,
    exp.Ordered,
    exp.Limit,
    exp.Offset,
    exp.Distinct,
    exp.Table,
    exp.TableAlias,
    exp.Column,
    exp.Identifier,
    exp.Alias,
    exp.Star,
)
VALUES = (
    exp.Literal,
    exp.Null,
    exp.Boolean,
    exp.Interval,
    exp.Var,
    exp.Tuple,
    exp.DataType,
    exp.DataTypeParam,
)
OPERATORS = (
    exp.Add,
    exp.Sub,
    exp.Mul,
    exp.Div,
    exp.Mod,
    exp.Neg,
    exp.Paren,
    exp.EQ,
    exp.NEQ,
    exp.GT,
    exp.GTE,
    exp.LT,
    exp.LTE,
    exp.And,
    exp.Or,
    exp.Not,
    exp.Between,
    exp.In,
    exp.Like,
    exp.ILike,
    exp.Is,
    exp.Exists,
    exp.DPipe,
)
FUNCTIONS = (
    exp.Count,
    exp.Sum,
    exp.Avg,
    exp.Min,
    exp.Max,
    exp.Round,
    exp.Abs,
    exp.Ceil,
    exp.Floor,
    exp.Coalesce,
    exp.Nullif,
    exp.Case,
    exp.If,
    exp.Cast,
    exp.Lower,
    exp.Upper,
    exp.Length,
    exp.Concat,
    exp.Extract,
    exp.TimestampTrunc,
    exp.TimeToStr,
    exp.CurrentDate,
    exp.CurrentTimestamp,
    exp.Window,
    exp.WindowSpec,
    exp.Filter,
    exp.RowNumber,
    exp.Rank,
    exp.DenseRank,
    exp.Lag,
    exp.Lead,
)
ALLOWED_NODES = frozenset(CLAUSES + VALUES + OPERATORS + FUNCTIONS)
# sqlglot usa otros nodos para las funciones propias de SQLite
SQLITE_NODES = ALLOWED_NODES | {
    exp.Glob,
    exp.GroupConcat,
    exp.Replace,
    exp.StrPosition,
    exp.Substring,
    exp.Trim,
    exp.TsOrDsToTimestamp,
    exp.Anonymous,
}
SQLITE_ANONYMOUS = {"date", "datetime", "julianday", "total"}
# Convertir a tipos como regclass permitiría consultar el catálogo del sistema
CAST_TYPES = frozenset(
    exp.DataType.Type[name]
    for name in (
        "INT",
        "BIGINT",
        "DECIMAL",
        "FLOAT",
        "DOUBLE",
        "TEXT",
        "VARCHAR",
        "DATE",
        "TIMESTAMP",
        "INTERVAL",
        "BOOLEAN",
    )
)
# PostgreSQL los trata como funciones aunque se escriban como si fueran columnas
RESERVED_NAMES = {
    "current_user",
    "session_user",
    "user",
    "current_role",
    "current_schema",
    "current_catalog",
    "system_user",
}


class UnsafeQueryError(Exception):
    pass


def validate_sql(
    sql: str,
    tables: Collection[str] = TABLES,
    schema: str = SCHEMA,
    blocked_columns: Collection[str] = (),
    dialect: str = "postgres",
) -> str:
    """Devuelve la consulta reescrita desde el árbol analizado o lanza UnsafeQueryError."""
    if len(sql) > MAX_LENGTH:
        raise UnsafeQueryError("La consulta es demasiado larga")
    try:
        statements = [s for s in sqlglot.parse(sql, dialect=dialect) if s is not None]
        if len(statements) != 1:
            raise UnsafeQueryError("Debe haber exactamente una sentencia")
        query = statements[0]
        if not isinstance(query, exp.Select | exp.SetOperation):
            raise UnsafeQueryError("Solo se permiten consultas de lectura")
        _check_nodes(query, dialect)
        _check_tables(query, tables, schema)
        _check_columns(query, blocked_columns)
        # Se ejecutará lo que se analizó, sin comentarios ni detalles que sqlglot haya ignorado
        return query.sql(dialect=dialect, comments=False)
    except (SqlglotError, RecursionError) as error:
        raise UnsafeQueryError("No se pudo analizar la consulta") from error


def _check_nodes(query: exp.Expression, dialect: str) -> None:
    allowed = SQLITE_NODES if dialect == "sqlite" else ALLOWED_NODES
    for node in query.walk():
        if type(node) not in allowed:
            raise UnsafeQueryError(f"Construcción no permitida: {node.key}")
        if isinstance(node, exp.Anonymous) and node.name.lower() not in SQLITE_ANONYMOUS:
            raise UnsafeQueryError(f"Función no permitida: {node.name}")
        if isinstance(node, exp.DataType) and node.this not in CAST_TYPES:
            raise UnsafeQueryError("Conversión a un tipo no permitido")
        if isinstance(node, exp.With):
            if node.parent is not query or node.args.get("recursive"):
                raise UnsafeQueryError("Solo se permite un WITH simple al inicio")
        if isinstance(node, exp.Column) and dialect == "postgres":
            name = node.this
            if isinstance(name, exp.Identifier) and not name.quoted:
                if name.this.lower() in RESERVED_NAMES:
                    raise UnsafeQueryError("Función del sistema no permitida")


def _name(identifier: exp.Identifier) -> str:
    # PostgreSQL pasa a minúsculas los nombres sin comillas y respeta los que las tienen
    return identifier.this if identifier.quoted else identifier.this.lower()


def _check_columns(query: exp.Expression, blocked: Collection[str]) -> None:
    for column in query.find_all(exp.Column):
        identifier = column.this
        if column.table and isinstance(identifier, exp.Identifier) and _name(identifier) in blocked:
            raise UnsafeQueryError("Función del sistema no permitida")


def _check_tables(query: exp.Expression, tables: Collection[str], schema: str) -> None:
    with_clause = next((node for node in query.walk() if isinstance(node, exp.With)), None)
    ctes = with_clause.expressions if with_clause else []
    visible: set[str] = set()
    checked: set[int] = set()

    # Cada CTE solo puede usar las anteriores, para que un nombre no oculte una tabla del sistema
    for cte in ctes:
        for table in cte.this.find_all(exp.Table):
            _check_table(table, visible, tables, schema)
            checked.add(id(table))
        visible.add(_name(cte.args["alias"].this))

    for table in query.find_all(exp.Table):
        if id(table) not in checked:
            _check_table(table, visible, tables, schema)


def _check_table(table: exp.Table, ctes: set[str], tables: Collection[str], schema: str) -> None:
    identifier, prefix = table.this, table.args.get("db")
    if not isinstance(identifier, exp.Identifier) or table.args.get("catalog"):
        raise UnsafeQueryError("Origen de datos no permitido")
    # En SQLite los nombres entre comillas tampoco distinguen mayúsculas
    name = identifier.this.lower() if schema == "main" else _name(identifier)
    if prefix is None and name in ctes:
        return
    if name not in tables or (prefix is not None and _name(prefix) != schema):
        raise UnsafeQueryError(f"Tabla no permitida: {name}")
