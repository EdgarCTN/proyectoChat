from cryptography.fernet import Fernet, InvalidToken

from app.models.connection import DatabaseConnection
from app.repositories.connections import ConnectionRepository
from app.repositories.external import ConnectionRejectedError, ExternalDatabase, Target
from app.schemas.connection import ConnectionRequest


class ConnectionService:
    def __init__(
        self, repository: ConnectionRepository, database: ExternalDatabase, key: str
    ) -> None:
        self.repository = repository
        self.database = database
        self.cipher = Fernet(key)

    def test(self, request: ConnectionRequest) -> list[str]:
        target = Target(
            request.host,
            request.port,
            request.database,
            request.username,
            request.password.get_secret_value(),
        )
        return list(self.database.read_schema(target).tables)

    def create(self, user_id: int, request: ConnectionRequest) -> DatabaseConnection:
        self.test(request)
        encrypted = self.cipher.encrypt(request.password.get_secret_value().encode())
        return self.repository.add(
            DatabaseConnection(
                user_id=user_id,
                password_encrypted=encrypted.decode(),
                **request.model_dump(exclude={"password"}),
            )
        )

    def target(self, user_id: int, connection_id: int) -> Target:
        saved = self.repository.get(user_id, connection_id)
        try:
            password = self.cipher.decrypt(saved.password_encrypted.encode()).decode()
        except InvalidToken as error:
            raise ConnectionRejectedError(
                "No se pudo leer la contraseña guardada. Borra la conexión y créala de nuevo."
            ) from error
        return Target(saved.host, saved.port, saved.database, saved.username, password)
