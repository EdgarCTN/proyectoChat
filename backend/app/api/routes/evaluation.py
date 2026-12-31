from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.api.dependencies import get_current_user
from app.evaluation.runner import RESULTS_PATH
from app.schemas.evaluation import ModelReport
from app.services.evaluation_report import build_reports

router = APIRouter(prefix="/api/evaluation", dependencies=[Depends(get_current_user)])


def get_results_path() -> Path:
    return RESULTS_PATH


@router.get("")
def read_evaluation(path: Annotated[Path, Depends(get_results_path)]) -> list[ModelReport]:
    """Solo lee lo ya evaluado: desde la web no se puede gastar la cuota de IA."""
    try:
        return build_reports(path)
    except (ValueError, TypeError, AttributeError) as error:
        raise HTTPException(503, "El archivo de resultados no se puede leer.") from error
