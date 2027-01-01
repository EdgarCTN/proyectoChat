import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from psycopg import OperationalError as DriverConnectionError
from sqlalchemy.exc import OperationalError

from app.ai.provider import ProviderError, ProviderNotConfiguredError, QuotaExceededError
from app.repositories.connections import ConnectionNameTakenError, ConnectionNotFoundError
from app.repositories.external import ConnectionFailedError, ConnectionRejectedError
from app.repositories.history import ConversationMismatchError, ConversationNotFoundError
from app.repositories.query import QueryFailedError, QueryTimeoutError
from app.repositories.sqlite import FileTooLargeError
from app.repositories.users import UsernameTakenError
from app.services.auth import InvalidCredentialsError, NotAuthenticatedError
from app.services.rate_limit import RateLimitExceededError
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


def handle_query_error(request: Request, error: Exception) -> JSONResponse:
    if isinstance(error, QueryTimeoutError):
        message = "La consulta tardó demasiado. Prueba con una pregunta más específica."
    else:
        logger.warning("La base rechazó la consulta: %s", error)
        message = "No se pudo ejecutar la consulta. Reformula la pregunta."
    return JSONResponse(status_code=422, content={"detail": message})


def handle_database_down(request: Request, error: Exception) -> JSONResponse:
    logger.error("Base de datos no disponible: %s", type(error).__name__)
    message = "La base de datos no está disponible."
    return JSONResponse(status_code=503, content={"detail": message})


AUTH_RESPONSES: dict[type[Exception], tuple[int, str]] = {
    NotAuthenticatedError: (401, "Inicia sesión para continuar."),
    InvalidCredentialsError: (401, "Usuario o contraseña incorrectos."),
    UsernameTakenError: (409, "Ese nombre de usuario ya está en uso."),
}


def handle_auth_error(request: Request, error: Exception) -> JSONResponse:
    code, message = AUTH_RESPONSES[type(error)]
    return JSONResponse(status_code=code, content={"detail": message})


def handle_rate_limit(request: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, RateLimitExceededError)
    return JSONResponse(
        status_code=429,
        content={"detail": "Demasiadas solicitudes. Espera un momento antes de reintentar."},
        headers={"Retry-After": str(error.retry_after)},
    )


def handle_missing_conversation(request: Request, error: Exception) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": "No se encontró la conversación."})


CONNECTION_RESPONSES: dict[type[Exception], tuple[int, str]] = {
    FileTooLargeError: (413, "El archivo supera el límite de 20 MB."),
    ConnectionNotFoundError: (404, "No se encontró la conexión."),
    ConnectionNameTakenError: (409, "Ya tienes una conexión con ese nombre."),
    ConversationMismatchError: (409, "Esa conversación pertenece a otra base de datos."),
    ConnectionFailedError: (
        422,
        "No se pudo conectar con la base. Revisa los datos y que esté activa.",
    ),
}


def handle_connection_error(request: Request, error: Exception) -> JSONResponse:
    code, message = CONNECTION_RESPONSES[type(error)]
    return JSONResponse(status_code=code, content={"detail": message})


def handle_rejected_connection(request: Request, error: Exception) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(error)})


def handle_invalid_request(request: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, RequestValidationError)
    # La respuesta por defecto repite lo recibido, contraseñas incluidas
    detail = [{key: item[key] for key in ("type", "loc", "msg")} for item in error.errors()]
    return JSONResponse(status_code=422, content={"detail": detail})


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ProviderError, handle_provider_error)
    app.add_exception_handler(UnsafeQueryError, handle_unsafe_query)
    for query_error in (QueryTimeoutError, QueryFailedError):
        app.add_exception_handler(query_error, handle_query_error)
    for connection_error in (OperationalError, DriverConnectionError):
        app.add_exception_handler(connection_error, handle_database_down)
    for auth_error in AUTH_RESPONSES:
        app.add_exception_handler(auth_error, handle_auth_error)
    app.add_exception_handler(RateLimitExceededError, handle_rate_limit)
    app.add_exception_handler(ConversationNotFoundError, handle_missing_conversation)
    for connection_request_error in CONNECTION_RESPONSES:
        app.add_exception_handler(connection_request_error, handle_connection_error)
    app.add_exception_handler(ConnectionRejectedError, handle_rejected_connection)
    app.add_exception_handler(RequestValidationError, handle_invalid_request)
