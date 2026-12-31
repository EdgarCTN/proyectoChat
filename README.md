# Chat con tu base de datos

Aplicación web para preguntar en español sobre datos de ventas ficticios. El sistema generará una consulta SQL, la validará y la ejecutará en modo de solo lectura.

Por ahora existen la base de datos con ventas ficticias, un usuario de solo lectura, una API con un endpoint de salud y una página que muestra el estado de la conexión.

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

## Pruebas

```bash
docker compose run --rm backend pytest
docker compose run --rm --no-deps backend ruff check .
docker compose run --rm --no-deps frontend npm test
docker compose run --rm --no-deps frontend npm run lint
docker compose run --rm --no-deps frontend npm run typecheck
```
