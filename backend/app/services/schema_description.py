from app.models import Base
from app.models.sales import SCHEMA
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
