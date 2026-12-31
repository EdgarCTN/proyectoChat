from fastapi import FastAPI

from app.api.errors import register_error_handlers
from app.api.routes import auth, health, query

app = FastAPI(title="Chat con tu base de datos")
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(query.router)
register_error_handlers(app)
