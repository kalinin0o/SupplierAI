import logging
import httpx
from contextlib import asynccontextmanager
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import router
from app.core.config import Settings, get_settings
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging
from app.db.session import create_database
from app.integrations.two_gis import TwoGISAdapter
from app.services.supplier import SupplierService


def create_app(settings: Settings | None = None) -> CORSMiddleware:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine, factory = create_database(settings)
        app.state.session_factory = factory
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(settings.two_gis_timeout, connect=4),
                                         follow_redirects=False, limits=httpx.Limits(max_connections=2)) as client:
                app.state.supplier_service = SupplierService(TwoGISAdapter(client, settings.two_gis_api_key), settings.supplier_result_limit)
                yield
        finally:
            await engine.dispose()

    app = FastAPI(title="SupplierAI", version="0.1.0", lifespan=lifespan)
    register_error_handlers(app)
    app.include_router(router)

    @app.middleware("http")
    async def request_logging(request: Request, call_next):
        request.state.request_id = str(uuid4())
        started = perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["X-Request-ID"] = request.state.request_id
            return response
        finally:
            logging.getLogger("app.requests").info("request_completed", extra={
                "request_id": request.state.request_id, "method": request.method,
                "status_code": status, "duration_ms": round((perf_counter() - started) * 1000, 2),
            })

    # Wrap the entire app so error responses also receive CORS headers.
    return CORSMiddleware(app, allow_origins=settings.cors_origins,
                          allow_methods=["GET", "PUT"], allow_headers=["Content-Type"],
                          expose_headers=["X-Request-ID"])
