from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.api.dependencies import SESSION_COOKIE, get_auth_service, get_current_user
from app.core.config import get_settings
from app.models.user import User
from app.schemas.auth import LoginRequest, RegisterRequest, UserResponse
from app.services.auth import AuthService

router = APIRouter(prefix="/api/auth", tags=["auth"])

Service = Annotated[AuthService, Depends(get_auth_service)]
CurrentUser = Annotated[User, Depends(get_current_user)]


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
def register(request: RegisterRequest, response: Response, service: Service) -> User:
    user = service.register(request.username, request.password)
    start_session(response, service, user)
    return user


@router.post("/login", response_model=UserResponse)
def login(request: LoginRequest, response: Response, service: Service) -> User:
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
