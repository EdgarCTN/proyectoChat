import json

from fastapi.testclient import TestClient

from app.api.dependencies import get_current_user
from app.api.routes.evaluation import get_results_path
from app.evaluation.cases import CASES
from app.main import app
from app.models.user import User


def test_report_requires_session():
    assert TestClient(app).get("/api/evaluation").status_code == 401


def test_report_summarizes_current_cases(tmp_path):
    path = tmp_path / "results.json"
    first, second = CASES[:2]
    saved = {
        first.id: {"question": first.question, "status": "correct", "seconds": 2, "sql": "x"},
        second.id: {"question": "texto anterior", "status": "wrong", "seconds": 9, "sql": None},
    }
    path.write_text(json.dumps({"modelo": saved}), encoding="utf-8")
    app.dependency_overrides[get_current_user] = lambda: User(id=1, username="prueba")
    app.dependency_overrides[get_results_path] = lambda: path
    try:
        [report] = TestClient(app).get("/api/evaluation").json()
        assert (report["correct"], len(report["cases"]), report["max_seconds"]) == (1, 1, 2)
        path.write_text("{", encoding="utf-8")
        assert TestClient(app).get("/api/evaluation").status_code == 503
    finally:
        app.dependency_overrides.clear()
