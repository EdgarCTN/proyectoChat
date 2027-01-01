from fastapi import FastAPI

from app.api.errors import register_error_handlers
from app.api.routes import auth, connections, evaluation, health, history, query

app = FastAPI(title="Chat con tu base de datos")
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(query.router)
app.include_router(connections.router)
app.include_router(history.router)
app.include_router(evaluation.router)
register_error_handlers(app)
