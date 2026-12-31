import json
import time
from collections.abc import Callable
from pathlib import Path

from app.ai.provider import ProviderError, QuotaExceededError, SqlGenerator
from app.evaluation.cases import Case
from app.evaluation.compare import same_result
from app.repositories.query import QueryFailedError, QueryRepository, QueryTimeoutError
from app.services.schema_description import describe_schema
from app.services.sql_validator import UnsafeQueryError, validate_sql

MAX_CONSECUTIVE_ERRORS = 3
RESULTS_PATH = Path(__file__).parents[2] / "evaluation_results.json"


def evaluate(case: Case, generator: SqlGenerator, repository: QueryRepository) -> dict:
    expected = repository.run(validate_sql(case.sql))
    start = time.perf_counter()
    generated = generator.generate(case.question, describe_schema())
    status, sql = "no_sql", generated.sql
    if sql is not None:
        try:
            sql = validate_sql(sql)
            actual = repository.run(sql)
            status = "correct" if same_result(expected, actual, case.ordered) else "wrong"
        except UnsafeQueryError:
            status = "rejected"
        except (QueryFailedError, QueryTimeoutError):
            status = "failed"
    seconds = round(time.perf_counter() - start, 2)
    return {"question": case.question, "status": status, "seconds": seconds, "sql": sql}


def run(
    cases: list[Case],
    generator: SqlGenerator,
    repository: QueryRepository,
    path: Path,
    model: str,
    delay: float = 0,
    limit: int | None = None,
    report: Callable[[str], None] = print,
) -> dict[str, dict]:
    saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    results = saved.setdefault(model, {})
    # Una pregunta editada se vuelve a evaluar
    pending = [c for c in cases if results.get(c.id, {}).get("question") != c.question][:limit]
    errors = 0
    for number, case in enumerate(pending, start=1):
        if number > 1:
            time.sleep(delay)
        try:
            results[case.id] = evaluate(case, generator, repository)
        except QuotaExceededError:
            report("Cuota agotada. Vuelve a ejecutar más tarde para continuar.")
            break
        except ProviderError:
            # No se guarda para reintentarlo en la siguiente ejecución
            report(f"{case.id}: el proveedor de IA falló")
            errors += 1
            if errors == MAX_CONSECUTIVE_ERRORS:
                report("Demasiados errores seguidos, se detiene.")
                break
            continue
        errors = 0
        path.write_text(json.dumps(saved, ensure_ascii=False, indent=2), encoding="utf-8")
        report(f"{case.id}: {results[case.id]['status']}")
    return {c.id: results[c.id] for c in cases if c.id in results}
