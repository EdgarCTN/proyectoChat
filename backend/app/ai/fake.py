from app.ai.provider import GeneratedSql


class FakeSqlGenerator:
    """Permite probar la aplicación sin gastar cuota ni tener clave."""

    def generate(self, question: str, schema: str, dialect: str = "PostgreSQL") -> GeneratedSql:
        return GeneratedSql(
            sql="SELECT count(*) AS total_orders FROM orders",
            explanation="Respuesta simulada: cuenta todos los pedidos.",
        )
