from typing import Annotated

from fastapi import Cookie, Depends

from app.core.config import get_settings
from app.core.database import get_engine
from app.models.user import User
from app.repositories.history import HistoryRepository
from app.repositories.rate_limits import RateLimitRepository
from app.repositories.users import UserRepository
from app.services.auth import AuthService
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
