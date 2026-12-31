from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, delete

from app.ai.factory import get_sql_generator
from app.ai.fake import FakeSqlGenerator
from app.api.dependencies import get_current_user, get_rate_limiter
from app.core.database import get_engine
from app.main import app
from app.models.rate_limit import RateLimitEvent
from app.models.user import User
from app.repositories.rate_limits import RateLimitRepository
from app.repositories.users import UserRepository
from app.services.rate_limit import RateLimitExceededError


@pytest.fixture
def two_users(reader: Connection):
    users = UserRepository(get_engine())
    created = [users.create(f"test_{uuid4().hex[:12]}", "hash") for _ in range(2)]
    yield created
    # El historial se borra en cascada junto con el usuario
    with get_engine().begin() as connection:
        connection.execute(delete(User).where(User.id.in_([user.id for user in created])))
        keys = [f"query:{user.id}" for user in created]
        connection.execute(delete(RateLimitEvent).where(RateLimitEvent.key.in_(keys)))
    app.dependency_overrides.clear()


def act_as(user: User) -> None:
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_sql_generator] = FakeSqlGenerator


def test_history_belongs_to_its_owner(two_users: list[User]) -> None:
    owner, other = two_users
    client = TestClient(app)
    act_as(owner)
    first = client.post("/api/query", json={"question": "primera pregunta"}).json()
    conversation = first["conversation_id"]
    client.post("/api/query", json={"question": "segunda", "conversation_id": conversation})

    assert [c["title"] for c in client.get("/api/conversations").json()] == ["primera pregunta"]
    messages = client.get(f"/api/conversations/{conversation}/messages").json()
    assert [m["question"] for m in messages] == ["primera pregunta", "segunda"]

    act_as(other)
    assert client.get("/api/conversations").json() == []
    assert client.get(f"/api/conversations/{conversation}/messages").status_code == 404
    intrusion = {"question": "intrusión", "conversation_id": conversation}
    assert client.post("/api/query", json=intrusion).status_code == 404


def test_questions_are_limited_per_user(two_users: list[User]) -> None:
    act_as(two_users[0])
    client = TestClient(app)
    codes = [client.post("/api/query", json={"question": "pedidos"}) for _ in range(6)]
    assert [response.status_code for response in codes] == [200] * 5 + [429]
    assert 0 < int(codes[-1].headers["retry-after"]) <= 61
    act_as(two_users[1])
    assert client.post("/api/query", json={"question": "pedidos"}).status_code == 200


def test_simultaneous_requests_cannot_exceed_the_limit(reader: Connection) -> None:
    repository = RateLimitRepository(get_engine())
    key = f"test:{uuid4().hex}"
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: repository.hit(key, [(3, 60)]), range(12)))
    with get_engine().begin() as connection:
        connection.execute(delete(RateLimitEvent).where(RateLimitEvent.key == key))
    assert results.count(None) == 3


@pytest.mark.parametrize("path", ["/api/auth/login", "/api/auth/register"])
def test_auth_endpoints_are_limited(path: str) -> None:
    class Full:
        def check(self, key: str, *rules: tuple[int, int]) -> None:
            raise RateLimitExceededError(30)

    app.dependency_overrides[get_rate_limiter] = Full
    try:
        body = {"username": "ana", "password": "clave-segura"}
        response = TestClient(app).post(path, json=body)
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 429
