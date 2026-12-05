from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from src.core.config import get_settings
from src.core.database import engine
from src.api.error_handlers import register_exception_handlers

from src.api.routes.auth import router as auth_router
from src.api.routes.tasks import router as tasks_router

from src.api.routes.admin import router as admin_router
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="REST API для управления пользовательскими задачами",
    debug=settings.debug,
    lifespan=lifespan,
)

register_exception_handlers(app)
app.include_router(auth_router)
app.include_router(tasks_router)
app.include_router(admin_router)

@app.get("/", tags=["System"])
async def root():
    return {
        "application": settings.app_name,
        "version": settings.app_version,
    }


@app.get("/health", tags=["System"])
async def health_check():
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))

    except (SQLAlchemyError, OSError):
        raise HTTPException(
            status_code=503,
            detail="Database unavailable",
        )

    return {
        "status": "ok",
        "database": "connected",
    }
