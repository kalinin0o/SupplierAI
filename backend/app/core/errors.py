import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from app.integrations.two_gis import TwoGISError
from sqlalchemy.exc import SQLAlchemyError

logger = logging.getLogger(__name__)


def error_response(request: Request, status: int, code: str, message: str, headers=None):
    request_id = getattr(request.state, "request_id", None)
    return JSONResponse(status_code=status, headers=headers,
                        content={"error": {"code": code, "message": message,
                                           "request_id": request_id}})


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(SQLAlchemyError)
    async def database_error(request: Request, exc: SQLAlchemyError):
        logger.error("database_error", extra={"request_id": getattr(request.state, "request_id", None),
                                              "error_type": type(exc).__name__})
        return error_response(request, 503, "database_unavailable", "Не удалось загрузить или сохранить заметки. Повторите позже.")

    @app.exception_handler(TwoGISError)
    async def two_gis_error(request: Request, exc: TwoGISError):
        headers = {"Retry-After": str(exc.retry_after)} if exc.retry_after else None
        return error_response(request, exc.status, exc.code, exc.message, headers)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        return error_response(request, exc.status_code, "http_error", str(exc.detail), exc.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        return error_response(request, 422, "validation_error", "Request validation failed")

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception):
        logger.error("unhandled_error", extra={"request_id": getattr(request.state, "request_id", None),
                                               "error_type": type(exc).__name__})
        return error_response(request, 500, "internal_error", "Internal server error")
