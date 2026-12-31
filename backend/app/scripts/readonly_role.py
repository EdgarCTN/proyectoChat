from psycopg import sql

from app.core.config import get_settings
from app.core.database import get_engine
from app.models import Base
from app.models.sales import SCHEMA


def main() -> None:
    settings = get_settings()
    role = sql.Identifier(settings.readonly_db_user)
    database = sql.Identifier(settings.postgres_db)
    password = sql.Literal(settings.readonly_db_password.get_secret_value())
    schema = sql.Identifier(SCHEMA)
    tables = sql.SQL(", ").join(
        sql.Identifier(table.schema, table.name)
        for table in Base.metadata.sorted_tables
        # Solo ventas: las tablas de la aplicación no se le deben dar nunca
        if table.schema == SCHEMA
    )

    statements = [
        sql.SQL(
            "ALTER ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT "
            "CONNECTION LIMIT 10 PASSWORD {}"
        ).format(role, password),
        # Por defecto cualquier usuario puede usar el esquema public y crear tablas temporales
        sql.SQL("REVOKE ALL ON SCHEMA public FROM PUBLIC"),
        sql.SQL("REVOKE TEMPORARY ON DATABASE {} FROM PUBLIC").format(database),
        sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(database, role),
        sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(schema, role),
        sql.SQL("GRANT SELECT ON {} TO {}").format(tables, role),
        # Son una segunda barrera, porque la sesión puede cambiar estos valores
        sql.SQL("ALTER ROLE {} SET default_transaction_read_only = on").format(role),
        sql.SQL("ALTER ROLE {} SET statement_timeout = '5s'").format(role),
        sql.SQL("ALTER ROLE {} SET search_path = {}").format(role, schema),
    ]

    with get_engine().begin() as connection:
        driver = connection.connection.driver_connection
        exists = driver.execute(
            "SELECT 1 FROM pg_roles WHERE rolname = %s", [settings.readonly_db_user]
        ).fetchone()
        if not exists:
            driver.execute(sql.SQL("CREATE ROLE {}").format(role))
        for statement in statements:
            driver.execute(statement)
    print("Usuario de solo lectura preparado")


if __name__ == "__main__":
    main()
