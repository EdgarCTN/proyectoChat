from collections.abc import Iterator

import pytest
from sqlalchemy import Connection, create_engine, text
from sqlalchemy.exc import OperationalError, ProgrammingError

from app.core.config import get_settings


@pytest.fixture
def reader() -> Iterator[Connection]:
    settings = get_settings()
    admin = create_engine(settings.database_url, connect_args={"connect_timeout": 2})
    try:
        admin.connect().close()
    except OperationalError:
        pytest.skip("No hay base de datos disponible")
    finally:
        admin.dispose()

    engine = create_engine(settings.readonly_database_url)
    with engine.connect() as connection:
        yield connection
    engine.dispose()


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
    ],
)
def test_reader_is_blocked_by_permissions(reader: Connection, statement: str) -> None:
    # Se quita el modo de solo lectura para comprobar que los permisos bastan
    reader.execute(text("SET TRANSACTION READ WRITE"))
    with pytest.raises(ProgrammingError) as error:
        reader.execute(text(statement))
    assert error.value.orig.sqlstate == "42501"
