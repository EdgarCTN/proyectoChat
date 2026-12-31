from fastapi import FastAPI

from app.api.routes import health

app = FastAPI(title="Chat con tu base de datos")
app.include_router(health.router)
