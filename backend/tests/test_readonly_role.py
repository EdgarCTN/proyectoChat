import pytest
from sqlalchemy import Connection, text
from sqlalchemy.exc import ProgrammingError


def test_reader_can_read_sales(reader: Connection) -> None:
    assert reader.execute(text("SELECT count(*) FROM orders")).scalar_one() > 0


@pytest.mark.parametrize(
    "statement",
    [
        "INSERT INTO sales.products VALUES (999, 'x', 'x', 1)",
        "UPDATE sales.orders SET status = 'cancelled'",
        "DELETE FROM sales.order_items",
        "TRUNCATE sales.order_items",
        "DROP TABLE sales.order_items",
        "CREATE TABLE sales.extra (id int)",
        "CREATE TABLE public.extra (id int)",
        "CREATE TEMP TABLE extra (id int)",
        "SELECT * FROM public.alembic_version",
        "SELECT * FROM public.users",
        "SELECT * FROM public.messages",
    ],
)
def test_reader_is_blocked_by_permissions(reader: Connection, statement: str) -> None:
    # Se quita el modo de solo lectura para comprobar que los permisos bastan
    reader.execute(text("SET TRANSACTION READ WRITE"))
    with pytest.raises(ProgrammingError) as error:
        reader.execute(text(statement))
    assert error.value.orig.sqlstate == "42501"
