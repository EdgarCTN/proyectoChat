from functools import lru_cache
from typing import Annotated

from fastapi import Cookie, Depends
from sqlalchemy import text

from app.core.config import get_settings
from app.core.database import get_engine
from app.models.user import User
from app.repositories.connections import ConnectionRepository
from app.repositories.external import IDENTITY, ExternalDatabase
from app.repositories.history import HistoryRepository
from app.repositories.mysql import MySqlDatabase
from app.repositories.rate_limits import RateLimitRepository
from app.repositories.sqlite import SqliteFiles
from app.repositories.users import UserRepository
from app.services.auth import AuthService
from app.services.connections import ConnectionService
from app.services.rate_limit import RateLimiter

SESSION_COOKIE = "session"


def get_auth_service() -> AuthService:
    settings = get_settings()
    return AuthService(
        UserRepository(get_engine()),
        settings.jwt_secret.get_secret_value(),
        settings.session_minutes,
    )


def get_current_user(
    service: Annotated[AuthService, Depends(get_auth_service)],
    token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> User:
    return service.user_from_token(token)


def get_rate_limiter() -> RateLimiter:
    return RateLimiter(RateLimitRepository(get_engine()))


def get_history_repository() -> HistoryRepository:
    return HistoryRepository(get_engine())


@lru_cache
def get_internal_identity() -> tuple:
    with get_engine().connect() as connection:
        return tuple(connection.execute(text(IDENTITY)).one())


def get_connection_service() -> ConnectionService:
    settings = get_settings()
    database = ExternalDatabase(
        get_internal_identity, settings.query_max_rows, settings.query_timeout_ms
    )
    files = SqliteFiles(
        settings.sqlite_dir,
        settings.sqlite_max_bytes,
        settings.query_max_rows,
        settings.query_timeout_ms,
    )
    return ConnectionService(
        ConnectionRepository(get_engine()),
        database,
        files,
        MySqlDatabase(settings.query_max_rows, settings.query_timeout_ms),
        settings.connections_key.get_secret_value(),
    )
