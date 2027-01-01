from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import TypeAdapter, ValidationError
from starlette.datastructures import UploadFile

from app.api.dependencies import get_connection_service, get_current_user
from app.core.config import get_settings
from app.models.connection import DatabaseConnection
from app.models.user import User
from app.repositories.sqlite import FileTooLargeError
from app.schemas.connection import (
    ConnectionName,
    ConnectionRequest,
    ConnectionResponse,
    ConnectionTestResponse,
)
from app.services.connections import ConnectionService

router = APIRouter(prefix="/api/connections", tags=["connections"])

CurrentUser = Annotated[User, Depends(get_current_user)]
Service = Annotated[ConnectionService, Depends(get_connection_service)]


@router.get("", response_model=list[ConnectionResponse])
def list_connections(user: CurrentUser, service: Service) -> list[DatabaseConnection]:
    return service.repository.list_for_user(user.id)


@router.post("/test", response_model=ConnectionTestResponse)
def test_connection(
    request: ConnectionRequest, user: CurrentUser, service: Service
) -> ConnectionTestResponse:
    return ConnectionTestResponse(tables=service.test(request))


@router.post("", response_model=ConnectionResponse, status_code=201)
def create_connection(
    request: ConnectionRequest, user: CurrentUser, service: Service
) -> DatabaseConnection:
    return service.create(user.id, request)


@router.post("/sqlite", response_model=ConnectionResponse, status_code=201)
async def upload_sqlite(
    request: Request, user: CurrentUser, service: Service
) -> DatabaseConnection:
    # El tamaño se comprueba antes de recibir el cuerpo, para no llenar el disco
    length = request.headers.get("content-length", "")
    if not length.isdigit():
        raise HTTPException(411, "Falta el tamaño del archivo.")
    if int(length) > get_settings().sqlite_max_bytes + 64 * 1024:
        raise FileTooLargeError
    async with request.form(max_files=1, max_fields=1) as form:
        file = form.get("file")
        try:
            name = TypeAdapter(ConnectionName).validate_python(form.get("name"))
        except ValidationError as error:
            raise HTTPException(422, "Escribe un nombre de hasta 60 caracteres.") from error
        if not isinstance(file, UploadFile):
            raise HTTPException(422, "Elige un archivo SQLite.")
        return await run_in_threadpool(
            service.create_sqlite, user.id, name, file.filename or "", file.file
        )


@router.delete("/{connection_id}", status_code=204)
def delete_connection(connection_id: int, user: CurrentUser, service: Service) -> Response:
    service.delete(user.id, connection_id)
    return Response(status_code=204)
