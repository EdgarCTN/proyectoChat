from collections.abc import Iterator

import pytest
from sqlalchemy import Connection, create_engine
from sqlalchemy.exc import OperationalError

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
