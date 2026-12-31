from app.ai.provider import GeneratedSql, SqlGenerator
from app.services.schema_description import describe_schema


class SqlGenerationService:
    def __init__(self, generator: SqlGenerator) -> None:
        self.generator = generator

    def generate(self, question: str) -> GeneratedSql:
        return self.generator.generate(question, describe_schema())
