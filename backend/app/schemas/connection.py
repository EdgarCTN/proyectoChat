from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints


def text(max_length: int, pattern: str | None = None) -> type:
    constraints = StringConstraints(
        strip_whitespace=True, min_length=1, max_length=max_length, pattern=pattern
    )
    return Annotated[str, constraints]


ConnectionName = text(60)


class ConnectionRequest(BaseModel):
    name: ConnectionName
    engine: Literal["postgresql", "mysql"] = "postgresql"
    # Sin barras ni comas: nada de sockets locales ni listas de servidores
    host: text(255, r"^[A-Za-z0-9._:-]+$")
    port: int = Field(default=5432, ge=1, le=65535)
    database: text(63, r"^[^=/\x00]+$")
    username: text(63, r"^[^\x00]+$")
    password: SecretStr = Field(min_length=1, max_length=128)


class ConnectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    engine: str
    host: str | None
    port: int | None
    database: str | None
    username: str | None


class ConnectionTestResponse(BaseModel):
    tables: list[str]
