import json
from pathlib import Path

from app.evaluation.cases import CASES
from app.schemas.evaluation import CaseResult, ModelReport


def build_reports(path: Path) -> list[ModelReport]:
    if not path.exists():
        return []
    saved = json.loads(path.read_text(encoding="utf-8"))
    reports = []
    for model, results in saved.items():
        # Un resultado de una pregunta que ya cambió no cuenta
        cases = [
            CaseResult(id=case.id, **results[case.id])
            for case in CASES
            if results.get(case.id, {}).get("question") == case.question
        ]
        if not cases:
            continue
        seconds = [case.seconds for case in cases]
        reports.append(
            ModelReport(
                model=model,
                total=len(CASES),
                correct=sum(case.status == "correct" for case in cases),
                average_seconds=round(sum(seconds) / len(seconds), 2),
                max_seconds=max(seconds),
                cases=cases,
            )
        )
    return reports
