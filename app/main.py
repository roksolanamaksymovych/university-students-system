"""Точка входу застосунку: збирає REST-контролери, обробник помилок та статичний фронтенд."""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

import app.models  # noqa: F401 — реєструє моделі в metadata
from app.api import academic, admin, auth, catalog, me, reports, schedule
from app.core.config import AppConfig
from app.core.database import Database
from app.domain.errors import DomainError
from app.events.bus import EventBus
from app.events.listeners import register_listeners


@asynccontextmanager
async def lifespan(_: FastAPI):
    Database().create_all()
    register_listeners(EventBus())
    yield


def create_app() -> FastAPI:
    config = AppConfig()
    application = FastAPI(title=config.app_name, version="1.0.0", lifespan=lifespan,
                          description="REST API системи обліку студентів та їх навчальних досягнень")

    @application.exception_handler(DomainError)
    async def domain_error_handler(_: Request, exc: DomainError):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    application.include_router(auth.router)
    for router in catalog.routers:
        application.include_router(router)
    for module in (academic, schedule, reports, me, admin):
        application.include_router(module.router)

    if config.frontend_dir.exists():
        application.mount("/static", StaticFiles(directory=config.frontend_dir), name="static")

        @application.get("/", include_in_schema=False)
        def index():
            return FileResponse(config.frontend_dir / "index.html")

    return application


app = create_app()
