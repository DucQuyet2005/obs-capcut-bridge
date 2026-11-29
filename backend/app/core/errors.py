import structlog
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

logger = structlog.get_logger(__name__)


def install_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, error: Exception) -> JSONResponse:
        logger.exception(
            "unhandled_request_error", path=request.url.path, error_type=type(error).__name__
        )
        return JSONResponse(
            status_code=500, content={"code": "internal_error", "detail": "Internal server error."}
        )
