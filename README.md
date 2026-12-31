# Chat con tu base de datos

Aplicación web para preguntar en español sobre datos de ventas ficticios. El sistema generará una consulta SQL, la validará y la ejecutará en modo de solo lectura.

Por ahora existen la base de datos con ventas ficticias, un usuario de solo lectura, una API que genera SQL con Gemini, lo valida y lo ejecuta en solo lectura y una página que muestra el estado de la conexión.

## Cómo ejecutarlo

Necesitas Docker Desktop.

```bash
cp .env.example .env
docker compose up --build -d
docker compose run --rm backend alembic upgrade head
docker compose run --rm backend python -m app.scripts.readonly_role
docker compose run --rm backend python -m app.scripts.seed
```

Abre http://localhost:3000 para ver la página. La API responde en http://localhost:8000/api/health.

Cambia las claves de ejemplo en `.env` antes del primer arranque.

## Preguntar

Crea una clave en https://aistudio.google.com y ponla en `GEMINI_API_KEY` dentro de `.env`. Luego abre http://localhost:8000/docs y prueba `POST /api/query`. Sin clave puedes usar `AI_PROVIDER=fake`.

En el plan gratuito de Gemini, Google usa el contenido para mejorar sus productos. No escribas datos personales en las preguntas.

## Validación del SQL

La respuesta de la IA se analiza con sqlglot antes de devolverla. Solo pasa una consulta de lectura sobre las tablas de ventas, formada por construcciones y funciones de una lista de permitidas. Lo demás se rechaza con el código 422.

La consulta se ejecuta con el usuario de solo lectura, en una transacción de lectura, con un máximo de 200 filas y 5 segundos.

## Pruebas

```bash
docker compose run --rm backend pytest
docker compose run --rm --no-deps backend ruff check .
docker compose run --rm --no-deps frontend npm test
docker compose run --rm --no-deps frontend npm run lint
docker compose run --rm --no-deps frontend npm run typecheck
```
