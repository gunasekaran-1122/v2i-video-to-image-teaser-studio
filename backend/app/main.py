import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app.core.config import settings
from app.api.routes.auth import router as auth_router
from app.api.routes.users import router as users_router
from app.api.routes.admin_users import router as admin_users_router
from app.api.routes.admin_storage import router as admin_storage_router
from app.api.routes.admin_jobs import router as admin_jobs_router
from app.api.routes.admin_analytics import router as admin_analytics_router
from app.api.routes.admin_audit import router as admin_audit_router
from app.api.routes.projects import router as projects_router
from app.api.routes.videos import router as videos_router
from app.api.routes.frames import router as frames_router
from app.api.routes.products import router as products_router
from app.api.routes.generations import router as generations_router
from app.api.routes.images import router as images_router
from app.api.routes.jobs import router as jobs_router

logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    debug=settings.debug,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix=settings.api_v1_prefix)
app.include_router(users_router, prefix=settings.api_v1_prefix)
app.include_router(admin_users_router, prefix=settings.api_v1_prefix)
app.include_router(admin_storage_router, prefix=settings.api_v1_prefix)
app.include_router(admin_jobs_router, prefix=settings.api_v1_prefix)
app.include_router(admin_analytics_router, prefix=settings.api_v1_prefix)
app.include_router(admin_audit_router, prefix=settings.api_v1_prefix)
app.include_router(projects_router, prefix=settings.api_v1_prefix)
app.include_router(videos_router, prefix=settings.api_v1_prefix)
app.include_router(frames_router, prefix=settings.api_v1_prefix)
app.include_router(products_router, prefix=settings.api_v1_prefix)
app.include_router(generations_router, prefix=settings.api_v1_prefix)
app.include_router(images_router, prefix=settings.api_v1_prefix)
app.include_router(jobs_router, prefix=settings.api_v1_prefix)


def _safe_validation_errors(errors: list[dict]) -> list[dict]:
    """Never echo submitted values (passwords/tokens) back to the client."""
    cleaned: list[dict] = []
    for error in errors:
        cleaned.append(
            {
                "loc": error.get("loc", []),
                "msg": error.get("msg", "Invalid value"),
                "type": error.get("type", "value_error"),
            }
        )
    return cleaned


@app.exception_handler(ValidationError)
async def validation_exception_handler(request: Request, exc: ValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "detail": _safe_validation_errors(
                exc.errors(include_url=False, include_context=False, include_input=False)
            ),
            "error": "validation_error",
        },
    )


@app.exception_handler(RequestValidationError)
async def request_validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "detail": _safe_validation_errors(list(exc.errors())),
            "error": "validation_error",
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error processing %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "error": "internal_error"},
    )


@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    return {"status": "ok", "environment": settings.app_env}

