from typing import Protocol

from pydantic import BaseModel


class GeneratedSql(BaseModel):
    # Queda vacío cuando la pregunta no se puede responder con los datos disponibles
    sql: str | None
    explanation: str


class SqlGenerator(Protocol):
    def generate(self, question: str, schema: str, dialect: str = "PostgreSQL") -> GeneratedSql: ...


class ProviderError(Exception):
    """El proveedor de IA falló o respondió algo inservible."""


class QuotaExceededError(ProviderError):
    """Se agotó la cuota del proveedor."""


class ProviderNotConfiguredError(ProviderError):
    """Falta la clave o la configuración del proveedor."""
