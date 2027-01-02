# Chat con tu base de datos

Aplicación web para preguntar en español sobre datos de ventas ficticios. El sistema generará una consulta SQL, la validará y la ejecutará en modo de solo lectura.

Por ahora existen la base de datos con ventas ficticias, un usuario de solo lectura, una API que genera SQL con Gemini, lo valida y lo ejecuta en solo lectura y una página para preguntar, ver la consulta, el resultado en una tabla y un gráfico, las conversaciones anteriores y las conexiones a bases PostgreSQL propias.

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

Pon en `JWT_SECRET` el resultado de `openssl rand -hex 32`. Pon en `CONNECTIONS_KEY` el resultado de `openssl rand -base64 32 | tr '+/' '-_'`. Cambia las claves de ejemplo en `.env` antes del primer arranque.

## Cuentas y sesiones

En http://localhost:3000 puedes crear una cuenta con usuario y contraseña. No se pide correo. La contraseña se guarda con Argon2 y la sesión es un JWT en una cookie `HttpOnly` que dura una hora. Al cerrar sesión se invalidan todos los tokens de la cuenta.

## Historial y límites

Cada pregunta respondida se guarda en una conversación que solo ve su dueño. Para continuarla, envía su `conversation_id`. Cada pregunta se interpreta por separado, sin usar las anteriores.

Cada usuario puede hacer 5 preguntas por minuto y 50 por día. Los ingresos y registros también tienen límite. Al superarlo, la API responde 429 con la cabecera `Retry-After`.

## Preguntar

Crea una clave en https://aistudio.google.com y ponla en `GEMINI_API_KEY` dentro de `.env`. Luego abre http://localhost:3000, ingresa y escribe tu pregunta. Sin clave puedes usar `AI_PROVIDER=fake`.

En el plan gratuito de Gemini, Google usa el contenido para mejorar sus productos. No escribas datos personales en las preguntas.

## Bases propias

En la página, «Agregar conexión» permite probar y guardar una base PostgreSQL. Se elige en el selector «Base de datos», cada una tiene su propio historial y al borrarla se borran sus conversaciones. También se puede elegir «MySQL» o «Archivo SQLite». Se leen las tablas del esquema `public`, hasta 40 tablas y 400 columnas. A Gemini van los nombres de tablas y columnas, los tipos, las relaciones y la pregunta, nunca filas ni credenciales. La contraseña se guarda cifrada con `CONNECTIONS_KEY`.

La aplicación rechaza usuarios que puedan escribir o crear objetos. Para crear uno de lectura, ejecuta como administrador en tu base:

```sql
CREATE ROLE lector LOGIN PASSWORD 'una_clave_larga';
GRANT CONNECT ON DATABASE mi_base TO lector;
GRANT USAGE ON SCHEMA public TO lector;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO lector;
```

En PostgreSQL 14 o anterior ejecuta además `REVOKE CREATE ON SCHEMA public FROM PUBLIC;`.

Una base instalada en tu Windows se alcanza desde Docker con el host `host.docker.internal`.

### Bases MySQL

Se admite MySQL 8, no MariaDB. El usuario solo puede tener `SELECT` y `SHOW VIEW`, sin roles:

```sql
CREATE USER 'lector'@'%' IDENTIFIED BY 'una_clave_larga';
GRANT SELECT ON mi_base.* TO 'lector'@'%';
```

La conexión con MySQL no usa TLS, así que úsala solo en una red de confianza.

Para probar con un servidor desechable y ejecutar las pruebas de MySQL (sin él se omiten):

```bash
docker compose --profile mysql up -d --wait
```

### Archivos SQLite

Se aceptan bases SQLite de hasta 20 MB, no volcados `.sql`. El archivo se guarda con un nombre generado en un volumen de Docker, fuera del proyecto, y se borra al borrar la conexión. Se abre en modo de solo lectura, un autorizador de SQLite solo permite leer sus tablas con funciones de una lista, y las consultas tienen el mismo límite de filas y de tiempo.

## Validación del SQL

La respuesta de la IA se analiza con sqlglot antes de devolverla. Solo pasa una consulta de lectura sobre las tablas de ventas, formada por construcciones y funciones de una lista de permitidas. Lo demás se rechaza con el código 422.

La consulta se ejecuta con el usuario de solo lectura, en una transacción de lectura, con un máximo de 200 filas y 5 segundos.

## Evaluación

31 preguntas con un SQL de referencia cada una. Se comparan los resultados, no el texto de las consultas. Se ignoran los nombres y el orden de las columnas, se admiten columnas de más y se redondea a dos decimales.

```bash
docker compose run --rm backend python -m app.scripts.evaluate --limit 3
docker compose run --rm backend python -m app.scripts.evaluate
```

Usa la cuota de Gemini. El avance se guarda en `backend/evaluation_results.json` por modelo y, si la cuota se agota, el mismo comando continúa. Con `--reset` empieza de cero. En la página, «Ver evaluación» muestra aciertos, errores y tiempos a quien haya ingresado. Desde la web solo se leen los resultados.

## Pruebas

GitHub Actions las ejecuta en cada push (`.github/workflows/ci.yml`) con PostgreSQL 17 y el proveedor de IA simulado.

```bash
docker compose run --rm backend pytest
docker compose run --rm --no-deps backend ruff check .
docker compose run --rm --no-deps frontend npm test
docker compose run --rm --no-deps frontend npm run lint
docker compose run --rm --no-deps frontend npm run typecheck
```
