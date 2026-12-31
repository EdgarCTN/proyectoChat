from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.ai.provider import ProviderError, ProviderNotConfiguredError, QuotaExceededError

RESPONSES: dict[type[ProviderError], tuple[int, str]] = {
    QuotaExceededError: (429, "Se agotó la cuota del servicio de IA. Inténtalo más tarde."),
    ProviderNotConfiguredError: (503, "El servicio de IA no está configurado."),
    ProviderError: (502, "El servicio de IA no pudo responder. Inténtalo de nuevo."),
}


def handle_provider_error(request: Request, error: Exception) -> JSONResponse:
    code, message = RESPONSES.get(type(error), RESPONSES[ProviderError])
    return JSONResponse(status_code=code, content={"detail": message})


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ProviderError, handle_provider_error)
