# Chat con tu base de datos

Aplicación web para preguntar en español sobre datos de ventas ficticios. El sistema generará una consulta SQL, la validará y la ejecutará en modo de solo lectura.

Por ahora existen la base de datos PostgreSQL y una API con un endpoint de salud.

## Cómo ejecutarlo

Necesitas Docker Desktop.

```bash
cp .env.example .env
docker compose up --build -d
curl http://localhost:8000/api/health
```

Cambia la clave de ejemplo en `.env` antes del primer arranque.

## Pruebas

```bash
docker compose run --rm --no-deps backend pytest
docker compose run --rm --no-deps backend ruff check .
```
