import re
from itertools import permutations

from app.repositories.query import QueryResult, Value

MAX_COLUMNS = 8
MIDNIGHT = re.compile(r"^(\d{4}-\d{2}-\d{2})T00:00:00(\+00:00)?$")


def _normalize(value: Value) -> Value:
    if isinstance(value, int | float):
        return round(float(value), 2)
    if isinstance(value, str):
        return MIDNIGHT.sub(r"\1", value)
    return value


def same_result(expected: QueryResult, actual: QueryResult, ordered: bool) -> bool:
    """Compara valores sin mirar nombres ni orden de columnas. Admite columnas de más."""
    if actual.truncated or len(expected.rows) != len(actual.rows):
        return False
    width = len(expected.columns)
    if not width <= len(actual.columns) <= MAX_COLUMNS:
        return False

    def prepare(rows: list[tuple]) -> list[tuple]:
        return rows if ordered else sorted(rows, key=repr)

    wanted = prepare([tuple(map(_normalize, row)) for row in expected.rows])
    return any(
        prepare([tuple(_normalize(row[i]) for i in chosen) for row in actual.rows]) == wanted
        for chosen in permutations(range(len(actual.columns)), width)
    )
