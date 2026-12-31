from alembic import context
from sqlalchemy import create_engine

from app.core.config import get_settings
from app.models import Base
from app.models.sales import SCHEMA


def include_name(name: str | None, type_: str, parent_names: dict) -> bool:
    # None es el esquema public, donde están las tablas de la aplicación
    return name in (None, SCHEMA) if type_ == "schema" else True


engine = create_engine(get_settings().database_url)
with engine.connect() as connection:
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        include_schemas=True,
        include_name=include_name,
    )
    with context.begin_transaction():
        context.run_migrations()
