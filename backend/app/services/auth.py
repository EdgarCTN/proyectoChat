from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError

from app.models.user import User
from app.repositories.users import UserRepository

ALGORITHM = "HS256"
hasher = PasswordHasher()
# Se verifica contra esta clave cuando el usuario no existe, para que el tiempo no lo delate
DUMMY_HASH = hasher.hash("clave-que-nadie-usa")


class InvalidCredentialsError(Exception):
    pass


class NotAuthenticatedError(Exception):
    pass


class AuthService:
    def __init__(self, repository: UserRepository, secret: str, lifetime_minutes: int) -> None:
        self.repository = repository
        self.secret = secret
        self.lifetime = timedelta(minutes=lifetime_minutes)

    def register(self, username: str, password: str) -> User:
        return self.repository.create(username, hasher.hash(password))

    def authenticate(self, username: str, password: str) -> User:
        user = self.repository.find_by_username(username)
        try:
            hasher.verify(user.password_hash if user else DUMMY_HASH, password)
        except VerificationError as error:
            raise InvalidCredentialsError from error
        if user is None:
            raise InvalidCredentialsError
        return user

    def create_token(self, user: User) -> str:
        now = datetime.now(UTC)
        payload = {
            "sub": str(user.id),
            "ver": user.token_version,
            "iat": now,
            "exp": now + self.lifetime,
        }
        return jwt.encode(payload, self.secret, algorithm=ALGORITHM)

    def user_from_token(self, token: str | None) -> User:
        if not token:
            raise NotAuthenticatedError
        try:
            # La lista fija de algoritmos impide aceptar tokens sin firma
            payload = jwt.decode(
                token,
                self.secret,
                algorithms=[ALGORITHM],
                options={"require": ["sub", "ver", "exp"]},
            )
            user_id = int(payload["sub"])
        except (jwt.InvalidTokenError, ValueError) as error:
            raise NotAuthenticatedError from error
        user = self.repository.find_by_id(user_id)
        if user is None or user.token_version != payload["ver"]:
            raise NotAuthenticatedError
        return user

    def logout(self, user: User) -> None:
        self.repository.revoke_tokens(user.id)
