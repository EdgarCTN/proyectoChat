from collections.abc import Iterator

import pytest
from sqlalchemy import Connection, create_engine
from sqlalchemy.exc import OperationalError

from app.api.dependencies import get_current_user, get_history_repository, get_rate_limiter
from app.core.config import get_settings
from app.main import app
from app.models.user import User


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


class NoLimit:
    def check(self, key: str, *rules: tuple[int, int]) -> None:
        pass


class NoHistory:
    def save(self, *args: object) -> int:
        return 1


def fake_session() -> None:
    app.dependency_overrides[get_current_user] = lambda: User(id=1, username="prueba")
    app.dependency_overrides[get_rate_limiter] = NoLimit
    app.dependency_overrides[get_history_repository] = NoHistory
