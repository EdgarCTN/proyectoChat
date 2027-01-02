import re

from app.models import Base
from app.models.sales import SCHEMA
from app.repositories.external import ExternalSchema
from app.services.demo_data import FIRST_DAY, LAST_DAY


def describe_schema() -> str:
    """Solo describe las tablas de ventas. Las de la aplicación nunca se envían a la IA."""
    lines = []
    for table in Base.metadata.sorted_tables:
        if table.schema != SCHEMA:
            continue
        columns = []
        for column in table.columns:
            text = f"{column.name} {column.type}"
            for key in column.foreign_keys:
                text += f" -> {key.column.table.name}.{key.column.name}"
            columns.append(text)
        lines.append(f"{table.name}({', '.join(columns)})")
    lines.append("orders.status es 'completed' o 'cancelled'.")
    lines.append("Las ventas e ingresos solo cuentan pedidos 'completed'.")
    lines.append("El importe de una línea es order_items.quantity * order_items.unit_price.")
    lines.append("Los importes están en soles.")
    lines.append(f"Hay datos desde {FIRST_DAY} hasta {LAST_DAY}.")
    return "\n".join(lines)


def describe_external_schema(schema: ExternalSchema, quote: str = '"') -> str:
    """Solo nombres, tipos y relaciones. Nunca filas ni datos de la conexión."""
    references = {
        (t, c): f"{_quote(rt, quote)}.{_quote(rc, quote)}" for t, c, rt, rc in schema.foreign_keys
    }
    lines = []
    for table, columns in schema.tables.items():
        parts = []
        for column, type_ in columns:
            part = f"{_quote(column, quote)} {type_}"
            if (table, column) in references:
                part += f" -> {references[table, column]}"
            parts.append(part)
        lines.append(f"{_quote(table, quote)}({', '.join(parts)})")
    return "\n".join(lines)


def _quote(name: str, quote: str) -> str:
    # Las mayúsculas y los símbolos obligan a usar comillas en PostgreSQL
    if re.fullmatch(r"[a-z_][a-z0-9_]*", name):
        return name
    return quote + name.replace(quote, quote * 2) + quote
