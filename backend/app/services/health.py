import logging

from sqlalchemy.exc import SQLAlchemyError

from app.repositories.health import HealthRepository
from app.schemas.health import HealthResponse

logger = logging.getLogger(__name__)


class HealthService:
    def __init__(self, repository: HealthRepository) -> None:
        self.repository = repository

    def check(self) -> HealthResponse:
        try:
            self.repository.ping()
        except SQLAlchemyError:
            # El detalle queda en los registros para no revelarlo al cliente
            logger.exception("No se pudo conectar con la base de datos")
            return HealthResponse(status="error", database="unavailable")
        return HealthResponse(status="ok", database="ok")
