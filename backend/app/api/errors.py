import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.ai.provider import ProviderError, ProviderNotConfiguredError, QuotaExceededError
from app.services.sql_validator import UnsafeQueryError

logger = logging.getLogger(__name__)

RESPONSES: dict[type[ProviderError], tuple[int, str]] = {
    QuotaExceededError: (429, "Se agotó la cuota del servicio de IA. Inténtalo más tarde."),
    ProviderNotConfiguredError: (503, "El servicio de IA no está configurado."),
    ProviderError: (502, "El servicio de IA no pudo responder. Inténtalo de nuevo."),
}


def handle_provider_error(request: Request, error: Exception) -> JSONResponse:
    code, message = RESPONSES.get(type(error), RESPONSES[ProviderError])
    return JSONResponse(status_code=code, content={"detail": message})


def handle_unsafe_query(request: Request, error: Exception) -> JSONResponse:
    logger.warning("Consulta rechazada: %s", error)
    message = "La consulta generada no pasó la validación de seguridad. Reformula la pregunta."
    return JSONResponse(status_code=422, content={"detail": message})


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ProviderError, handle_provider_error)
    app.add_exception_handler(UnsafeQueryError, handle_unsafe_query)
