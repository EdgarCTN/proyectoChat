import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.api.routes.health import get_health_service
from app.main import app
from app.services.health import HealthService


class FakeRepository:
    def __init__(self, fails: bool) -> None:
        self.fails = fails

    def ping(self) -> None:
        if self.fails:
            raise OperationalError("SELECT 1", {}, Exception("sin conexión"))


@pytest.mark.parametrize(
    ("fails", "code", "body"),
    [
        (False, 200, {"status": "ok", "database": "ok"}),
        (True, 503, {"status": "error", "database": "unavailable"}),
    ],
)
def test_health(fails: bool, code: int, body: dict[str, str]) -> None:
    app.dependency_overrides[get_health_service] = lambda: HealthService(FakeRepository(fails))
    try:
        response = TestClient(app).get("/api/health")
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == code
    assert response.json() == body
