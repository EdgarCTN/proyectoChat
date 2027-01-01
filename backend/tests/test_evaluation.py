import pytest

from app.ai.provider import GeneratedSql, QuotaExceededError
from app.core.database import get_readonly_engine
from app.evaluation.cases import CASES
from app.evaluation.compare import same_result
from app.evaluation.runner import run
from app.repositories.query import QueryRepository, QueryResult
from app.services.sql_validator import validate_sql


def result(*rows: list, columns: int = 2) -> QueryResult:
    return QueryResult([f"c{i}" for i in range(columns)], list(rows), False)


def test_cases_are_valid():
    assert len(CASES) >= 30
    assert len({case.id for case in CASES}) == len(CASES)
    for case in CASES:
        validate_sql(case.sql)


def test_compare_ignores_names_column_order_and_extra_columns():
    expected = result(["Lima", 2], ["Cusco", 1.004])
    actual = result([7, 1.0, "Cusco"], [8, 2, "Lima"], columns=3)
    assert same_result(expected, actual, ordered=False)
    assert not same_result(expected, actual, ordered=True)


def test_compare_keeps_values_of_each_row_together():
    expected = result(["Lima", 2], ["Cusco", 1])
    assert not same_result(expected, result(["Lima", 1], ["Cusco", 2]), ordered=False)


class Repository:
    def run(self, sql: str) -> QueryResult:
        return result([1], columns=1)


class Generator:
    def __init__(self, quota: int) -> None:
        self.quota = quota

    def generate(self, question: str, schema: str, dialect: str = "") -> GeneratedSql:
        if self.quota == 0:
            raise QuotaExceededError
        self.quota -= 1
        return GeneratedSql(sql="SELECT count(*) FROM orders", explanation="")


def test_run_resumes_after_quota(tmp_path):
    path = tmp_path / "results.json"
    cases = CASES[:3]
    first = run(cases, Generator(2), Repository(), path, "m", report=lambda _: None)
    assert list(first) == [case.id for case in cases[:2]]
    generator = Generator(5)
    second = run(cases, generator, Repository(), path, "m", report=lambda _: None)
    assert len(second) == 3
    assert generator.quota == 4


@pytest.mark.usefixtures("reader")
def test_reference_queries_return_data():
    repository = QueryRepository(get_readonly_engine(), 200, 5000)
    for case in CASES:
        data = repository.run(validate_sql(case.sql))
        assert data.rows and not data.truncated, case.id
        assert data.rows[0][0] is not None, case.id
