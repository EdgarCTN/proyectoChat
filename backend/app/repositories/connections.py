from sqlalchemy import Engine, delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.connection import DatabaseConnection


class ConnectionNotFoundError(Exception):
    pass


class ConnectionNameTakenError(Exception):
    pass


class ConnectionRepository:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def add(self, connection: DatabaseConnection) -> DatabaseConnection:
        try:
            with Session(self.engine, expire_on_commit=False) as session, session.begin():
                session.add(connection)
        except IntegrityError as error:
            raise ConnectionNameTakenError from error
        return connection

    def list_for_user(self, user_id: int) -> list[DatabaseConnection]:
        query = (
            select(DatabaseConnection)
            .where(DatabaseConnection.user_id == user_id)
            .order_by(DatabaseConnection.id)
        )
        with Session(self.engine) as session:
            return list(session.scalars(query))

    def get(self, user_id: int, connection_id: int) -> DatabaseConnection:
        # Filtrar también por usuario impide usar conexiones ajenas cambiando el número
        query = select(DatabaseConnection).where(
            DatabaseConnection.id == connection_id, DatabaseConnection.user_id == user_id
        )
        with Session(self.engine) as session:
            connection = session.scalar(query)
        if connection is None:
            raise ConnectionNotFoundError
        return connection

    def delete(self, user_id: int, connection_id: int) -> None:
        self.get(user_id, connection_id)
        with Session(self.engine) as session, session.begin():
            session.execute(
                delete(DatabaseConnection).where(DatabaseConnection.id == connection_id)
            )
