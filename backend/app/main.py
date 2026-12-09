"""FastAPI application entry point, middleware, and global JSON error handlers."""

from contextlib import asynccontextmanager
import logging
from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import httpx
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import Settings, get_settings
from app.database import init_db
from app.errors import AppAPIError
from app.routers.enquiries import router as enquiries_router
from app.schemas import ErrorBody, ErrorDetailItem, ErrorResponse

logger = logging.getLogger("coaching_tracker")

_HTTP_CODE_MAP = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    422: "VALIDATION_ERROR",
}


def _configure_logging(level: str) -> None:
    """Configure application logging level."""
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )


def _format_validation_field(err: dict[str, object]) -> str:
    """Convert Pydantic error location tuples to clean dotted field names."""
    if err.get("type") == "json_invalid":
        return "body"
    loc = tuple(err.get("loc", ()))
    if len(loc) >= 2 and loc[0] == "body" and isinstance(loc[1], int):
        return "body"
    parts = [str(part) for part in loc if part not in ("body", "query", "path")]
    return ".".join(parts) if parts else "request"


def create_app(
    settings: Settings | None = None,
    *,
    turso_transport: httpx.BaseTransport | None = None,
) -> FastAPI:
    """Create and configure a FastAPI application instance."""
    active_settings = settings or get_settings()
    _configure_logging(active_settings.log_level)

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI):
        turso_executor = init_db(active_settings, transport=turso_transport)
        app_instance.state.turso_executor = turso_executor
        try:
            yield
        finally:
            turso_executor.close()

    application = FastAPI(
        title=active_settings.app_name,
        version="0.1.0",
        lifespan=lifespan,
    )

    if settings is not None:
        application.dependency_overrides[get_settings] = lambda: active_settings

    application.add_middleware(
        CORSMiddleware,
        allow_origins=active_settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
    )

    @application.exception_handler(AppAPIError)
    async def handle_app_error(_: Request, exc: AppAPIError) -> JSONResponse:
        body = ErrorResponse(
            error=ErrorBody(
                code=exc.code,
                message=exc.message,
                details=exc.details,
            )
        )
        return JSONResponse(status_code=exc.status_code, content=body.model_dump(exclude_none=True))

    @application.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        details = [
            ErrorDetailItem(
                field=_format_validation_field(err),
                message=str(err.get("msg", "Invalid value")),
            )
            for err in exc.errors()
        ]
        body = ErrorResponse(
            error=ErrorBody(
                code="VALIDATION_ERROR",
                message="Request validation failed",
                details=details,
            )
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=body.model_dump(exclude_none=True),
        )

    @application.exception_handler(StarletteHTTPException)
    async def handle_http_exception(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = _HTTP_CODE_MAP.get(exc.status_code, f"HTTP_{exc.status_code}")
        message = exc.detail if isinstance(exc.detail, str) else "Request failed"
        body = ErrorResponse(
            error=ErrorBody(
                code=code,
                message=message,
            )
        )
        return JSONResponse(status_code=exc.status_code, content=body.model_dump(exclude_none=True))

    @application.exception_handler(Exception)
    async def handle_unexpected_exception(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled exception during request processing: %s", exc)
        body = ErrorResponse(
            error=ErrorBody(
                code="INTERNAL_ERROR",
                message="An unexpected internal error occurred",
            )
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=body.model_dump(exclude_none=True),
        )

    @application.get("/health", tags=["health"])
    def health_check() -> dict[str, str]:
        """Liveness check endpoint."""
        return {"status": "ok"}

    application.include_router(enquiries_router)

    if active_settings.frontend_dist_dir:
        dist_path = Path(active_settings.frontend_dist_dir)
        index_file = dist_path / "index.html"
        assets_dir = dist_path / "assets"
        if assets_dir.is_dir():
            application.mount("/assets", StaticFiles(directory=assets_dir), name="assets")
        if index_file.is_file():

            @application.get("/", include_in_schema=False)
            def serve_frontend() -> FileResponse:
                """Serve the built React SPA entrypoint."""
                return FileResponse(index_file)

    return application


app = create_app()
