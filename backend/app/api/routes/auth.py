from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.api.dependencies import (
    SESSION_COOKIE,
    get_auth_service,
    get_current_user,
    get_rate_limiter,
)
from app.core.config import get_settings
from app.models.user import User
from app.schemas.auth import LoginRequest, RegisterRequest, UserResponse
from app.services.auth import AuthService
from app.services.rate_limit import RateLimiter

router = APIRouter(prefix="/api/auth", tags=["auth"])

Service = Annotated[AuthService, Depends(get_auth_service)]
CurrentUser = Annotated[User, Depends(get_current_user)]
Limiter = Annotated[RateLimiter, Depends(get_rate_limiter)]


def start_session(response: Response, service: AuthService, user: User) -> None:
    settings = get_settings()
    # HttpOnly impide que un script lea el token y Strict que otro sitio lo envíe
    response.set_cookie(
        SESSION_COOKIE,
        service.create_token(user),
        max_age=settings.session_minutes * 60,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
    )


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(
    request: RegisterRequest, response: Response, service: Service, limiter: Limiter
) -> User:
    # El límite es global porque detrás del proxy no hay una IP de confianza
    limiter.check("register:all", (get_settings().register_limit_global, 3600))
    user = service.register(request.username, request.password)
    start_session(response, service, user)
    return user


@router.post("/login", response_model=UserResponse)
def login(request: LoginRequest, response: Response, service: Service, limiter: Limiter) -> User:
    settings = get_settings()
    # Frena a quien prueba muchas contraseñas, en una cuenta o repartidas entre varias
    limiter.check(f"login:{request.username}", (settings.login_limit_per_user, 300))
    limiter.check("login:all", (settings.login_limit_global, 60))
    user = service.authenticate(request.username, request.password)
    start_session(response, service, user)
    return user


@router.get("/me", response_model=UserResponse)
def read_current_user(user: CurrentUser) -> User:
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, user: CurrentUser, service: Service) -> None:
    service.logout(user)
    response.delete_cookie(SESSION_COOKIE)
