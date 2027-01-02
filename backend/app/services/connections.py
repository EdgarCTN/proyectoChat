from typing import BinaryIO

from cryptography.fernet import Fernet, InvalidToken

from app.models.connection import DatabaseConnection
from app.repositories.connections import ConnectionRepository
from app.repositories.external import ConnectionRejectedError, ExternalDatabase, Target
from app.repositories.mysql import MySqlDatabase
from app.repositories.sqlite import SqliteFiles
from app.schemas.connection import ConnectionRequest


class ConnectionService:
    def __init__(
        self,
        repository: ConnectionRepository,
        database: ExternalDatabase,
        files: SqliteFiles,
        mysql: MySqlDatabase,
        key: str,
    ) -> None:
        self.repository = repository
        self.database = database
        self.files = files
        self.mysql = mysql
        self.cipher = Fernet(key)

    def test(self, request: ConnectionRequest) -> list[str]:
        target = Target(
            request.host,
            request.port,
            request.database,
            request.username,
            request.password.get_secret_value(),
        )
        server = self.mysql if request.engine == "mysql" else self.database
        return list(server.read_schema(target).tables)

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

    def create_sqlite(
        self, user_id: int, name: str, original_name: str, source: BinaryIO
    ) -> DatabaseConnection:
        if original_name.lower().endswith(".sql"):
            raise ConnectionRejectedError("No se aceptan archivos .sql, solo bases SQLite.")
        filename = self.files.save(source)
        try:
            self.files.read_schema(filename)
            return self.repository.add(
                DatabaseConnection(user_id=user_id, name=name, engine="sqlite", filename=filename)
            )
        except Exception:
            # Un archivo sin conexión quedaría ocupando disco
            self.files.delete(filename)
            raise

    def delete(self, user_id: int, connection_id: int) -> None:
        saved = self.repository.get(user_id, connection_id)
        self.repository.delete(user_id, connection_id)
        if saved.filename:
            self.files.delete(saved.filename)

    def target(self, saved: DatabaseConnection) -> Target:
        try:
            password = self.cipher.decrypt(saved.password_encrypted.encode()).decode()
        except InvalidToken as error:
            raise ConnectionRejectedError(
                "No se pudo leer la contraseña guardada. Borra la conexión y créala de nuevo."
            ) from error
        return Target(saved.host, saved.port, saved.database, saved.username, password)
