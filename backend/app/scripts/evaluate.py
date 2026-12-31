import argparse
from collections import Counter

from app.ai.factory import get_sql_generator
from app.core.config import get_settings
from app.core.database import get_readonly_engine
from app.evaluation.cases import CASES
from app.evaluation.runner import RESULTS_PATH, run
from app.repositories.query import QueryRepository


def main() -> None:
    parser = argparse.ArgumentParser(description="Evalúa el SQL generado")
    parser.add_argument("--delay", type=float, default=10, help="segundos entre preguntas")
    parser.add_argument("--limit", type=int, help="máximo de preguntas en esta ejecución")
    parser.add_argument("--reset", action="store_true", help="borra el avance guardado")
    args = parser.parse_args()
    if args.reset:
        RESULTS_PATH.unlink(missing_ok=True)

    settings = get_settings()
    model = "fake" if settings.ai_provider == "fake" else settings.gemini_model
    repository = QueryRepository(
        get_readonly_engine(), settings.query_max_rows, settings.query_timeout_ms
    )
    results = run(
        CASES, get_sql_generator(), repository, RESULTS_PATH, model, args.delay, args.limit
    )

    counts = Counter(result["status"] for result in results.values())
    print(f"\nModelo: {model}. Evaluadas {len(results)} de {len(CASES)}.")
    for status, total in counts.most_common():
        print(f"  {status}: {total}")
    if results:
        seconds = sum(result["seconds"] for result in results.values())
        print(f"Aciertos: {counts['correct'] / len(results):.0%}")
        print(f"Tiempo medio: {seconds / len(results):.2f} s")


if __name__ == "__main__":
    main()
