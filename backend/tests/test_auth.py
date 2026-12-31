from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, delete

from app.api.dependencies import SESSION_COOKIE, get_auth_service, get_rate_limiter
from app.core.database import get_engine
from app.main import app
from app.models.user import User
from app.repositories.users import UsernameTakenError, UserRepository
from app.services.auth import AuthService
from tests.conftest import NoLimit

SECRET = "clave-de-prueba-con-mas-de-32-caracteres"
CREDENTIALS = {"username": "Ana_01", "password": "una-clave-segura"}


class MemoryUsers:
    def __init__(self) -> None:
        self.users: dict[int, User] = {}

    def create(self, username: str, password_hash: str) -> User:
        if self.find_by_username(username):
            raise UsernameTakenError
        user = User(
            id=len(self.users) + 1,
            username=username,
            password_hash=password_hash,
            token_version=0,
        )
        self.users[user.id] = user
        return user

    def find_by_username(self, username: str) -> User | None:
        return next((u for u in self.users.values() if u.username == username), None)

    def find_by_id(self, user_id: int) -> User | None:
        return self.users.get(user_id)

    def revoke_tokens(self, user_id: int) -> None:
        self.users[user_id].token_version += 1


@pytest.fixture
def users() -> MemoryUsers:
    return MemoryUsers()


@pytest.fixture
def client(users: MemoryUsers):
    app.dependency_overrides[get_auth_service] = lambda: AuthService(users, SECRET, 60)
    app.dependency_overrides[get_rate_limiter] = NoLimit
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_register_starts_a_safe_session(client: TestClient, users: MemoryUsers) -> None:
    response = client.post("/api/auth/register", json=CREDENTIALS)
    assert response.status_code == 201
    assert response.json() == {"username": "ana_01"}
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    assert users.users[1].password_hash.startswith("$argon2id$")
    assert client.get("/api/auth/me").json() == {"username": "ana_01"}


def test_rejects_duplicates_and_bad_input(client: TestClient) -> None:
    client.post("/api/auth/register", json=CREDENTIALS)
    assert client.post("/api/auth/register", json=CREDENTIALS).status_code == 409
    short = {"username": "luis", "password": "corta"}
    assert client.post("/api/auth/register", json=short).status_code == 422
    strange = {"username": "a b", "password": "una-clave-segura"}
    assert client.post("/api/auth/register", json=strange).status_code == 422


def test_login_does_not_reveal_which_part_failed(client: TestClient) -> None:
    client.post("/api/auth/register", json=CREDENTIALS)
    wrong = client.post("/api/auth/login", json={**CREDENTIALS, "password": "otra"})
    unknown = client.post("/api/auth/login", json={**CREDENTIALS, "username": "nadie"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert client.post("/api/auth/login", json=CREDENTIALS).status_code == 200


def test_logout_revokes_the_token(client: TestClient) -> None:
    client.post("/api/auth/register", json=CREDENTIALS)
    token = client.cookies[SESSION_COOKIE]
    assert client.post("/api/auth/logout").status_code == 204
    client.cookies.set(SESSION_COOKIE, token)
    assert client.get("/api/auth/me").status_code == 401


def forged(secret: str | None, algorithm: str, minutes: int) -> str:
    payload = {"sub": "1", "ver": 0, "exp": datetime.now(UTC) + timedelta(minutes=minutes)}
    return jwt.encode(payload, secret, algorithm=algorithm)


@pytest.mark.parametrize(
    "token",
    [
        forged("otra-clave-distinta-de-mas-de-32-caracteres", "HS256", 5),
        forged(SECRET, "HS256", -5),
        forged(None, "none", 5),
        "no-es-un-token",
    ],
)
def test_rejects_invalid_tokens(client: TestClient, token: str) -> None:
    client.post("/api/auth/register", json=CREDENTIALS)
    client.cookies.clear()
    client.cookies.set(SESSION_COOKIE, token)
    assert client.get("/api/auth/me").status_code == 401


def test_query_requires_a_session(client: TestClient) -> None:
    assert client.post("/api/query", json={"question": "ventas"}).status_code == 401


def test_user_repository_with_postgres(reader: Connection) -> None:
    repository = UserRepository(get_engine())
    name = f"test_{uuid4().hex[:12]}"
    user = repository.create(name, "hash")
    try:
        with pytest.raises(UsernameTakenError):
            repository.create(name, "hash")
        repository.revoke_tokens(user.id)
        assert repository.find_by_id(user.id).token_version == 1
    finally:
        with get_engine().begin() as connection:
            connection.execute(delete(User).where(User.id == user.id))
