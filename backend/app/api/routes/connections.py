from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.api.dependencies import get_connection_service, get_current_user
from app.models.connection import DatabaseConnection
from app.models.user import User
from app.schemas.connection import ConnectionRequest, ConnectionResponse, ConnectionTestResponse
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


@router.delete("/{connection_id}", status_code=204)
def delete_connection(connection_id: int, user: CurrentUser, service: Service) -> Response:
    service.repository.delete(user.id, connection_id)
    return Response(status_code=204)
