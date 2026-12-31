from functools import lru_cache

from google import genai
from google.genai import types

from app.ai.fake import FakeSqlGenerator
from app.ai.gemini import GeminiSqlGenerator
from app.ai.provider import ProviderNotConfiguredError, SqlGenerator
from app.core.config import get_settings


@lru_cache
def get_sql_generator() -> SqlGenerator:
    settings = get_settings()
    if settings.ai_provider == "fake":
        return FakeSqlGenerator()
    key = settings.gemini_api_key.get_secret_value()
    if not key:
        raise ProviderNotConfiguredError
    client = genai.Client(
        api_key=key,
        # El tiempo va en milisegundos; un solo intento evita gastar cuota en reintentos
        http_options=types.HttpOptions(
            timeout=20_000, retry_options=types.HttpRetryOptions(attempts=1)
        ),
    )
    return GeminiSqlGenerator(client, settings.gemini_model)
