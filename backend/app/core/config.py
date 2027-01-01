from functools import lru_cache
from typing import Literal

from cryptography.fernet import Fernet
from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings
from sqlalchemy import URL


class Settings(BaseSettings):
    postgres_user: str
    postgres_password: SecretStr
    postgres_db: str
    postgres_host: str = "db"
    postgres_port: int = 5432
    readonly_db_user: str
    readonly_db_password: SecretStr
    ai_provider: Literal["gemini", "fake"] = "gemini"
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-3.5-flash-lite"
    query_max_rows: int = 200
    query_timeout_ms: int = 5000
    # Una clave corta permitiría adivinarla y falsificar sesiones
    jwt_secret: SecretStr = Field(min_length=32)
    # Cifra las contraseñas de las bases que guardan los usuarios
    connections_key: SecretStr
    sqlite_dir: str = "/data"
    sqlite_max_bytes: int = 20 * 1024 * 1024
    session_minutes: int = 60
    cookie_secure: bool = False
    query_limit_per_minute: int = 5
    query_limit_per_day: int = 50
    login_limit_per_user: int = 5
    login_limit_global: int = 30
    register_limit_global: int = 10

    @field_validator("connections_key")
    @classmethod
    def check_connections_key(cls, value: SecretStr) -> SecretStr:
        # Falla al arrancar y no al guardar la primera conexión
        Fernet(value.get_secret_value())
        return value

    @model_validator(mode="after")
    def check_distinct_users(self) -> "Settings":
        # Si fueran el mismo, al preparar permisos se le quitarían al administrador
        if self.readonly_db_user == self.postgres_user:
            raise ValueError("READONLY_DB_USER debe ser distinto de POSTGRES_USER")
        return self

    @property
    def database_url(self) -> URL:
        return self._url(self.postgres_user, self.postgres_password)

    @property
    def readonly_database_url(self) -> URL:
        return self._url(self.readonly_db_user, self.readonly_db_password)

    def _url(self, user: str, password: SecretStr) -> URL:
        # URL.create evita errores si la clave tiene símbolos como @ o /
        return URL.create(
            "postgresql+psycopg",
            username=user,
            password=password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
