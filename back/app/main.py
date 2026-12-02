"""GEM Backend FastAPI Application entry point."""
from uuid import UUID

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.auth import router as auth_router
from app.api.chat import router as chat_router
from app.api.content import router as content_router
from app.api.middleware import LoggingMiddleware
from app.api.places import router as places_router
from app.api.speech import router as speech_router
from app.api.tours import router as tours_router
from app.config import settings
from app.contracts.chat import ErrorBody, ErrorResponse
from app.logging import setup_logging


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    setup_logging(level="DEBUG" if settings.debug else "INFO")

    app = FastAPI(
        title=settings.app_name,
        debug=settings.debug,
    )

    # Register middleware
    app.add_middleware(LoggingMiddleware)

    @app.exception_handler(RequestValidationError)
    async def chat_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        """Keep malformed UC-05 requests within its documented error envelope."""
        if request.url.path != "/api/v1/chat":
            return JSONResponse(status_code=422, content={"detail": exc.errors()})

        body = exc.body if isinstance(exc.body, dict) else {}
        try:
            request_id = UUID(str(body.get("request_id")))
        except (TypeError, ValueError, AttributeError):
            request_id = None
        return JSONResponse(
            status_code=422,
            content=ErrorResponse(
                request_id=request_id,
                error=ErrorBody(
                    code="invalid_input",
                    message="Request contains missing or invalid fields.",
                ),
            ).model_dump(mode="json"),
        )

    # Register API routers
    app.include_router(chat_router)
    app.include_router(places_router)
    app.include_router(content_router)
    app.include_router(tours_router)
    app.include_router(auth_router)
    app.include_router(speech_router)

    @app.get("/")
    async def root() -> dict[str, str]:
        """Root endpoint placeholder."""
        return {"message": "GEM Backend API is running"}

    @app.get("/health")
    async def health() -> dict[str, str]:
        """Basic application health check."""
        return {"status": "ok"}

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=settings.debug)
