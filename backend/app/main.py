"""FastAPI application factory — app entry point."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.api.v1.router import api_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan — startup and shutdown logic."""
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    (Path(settings.upload_dir) / "thumbnails").mkdir(parents=True, exist_ok=True)
    print(f"{settings.app_name} starting up [{settings.app_env}]")
    yield
    print(f"{settings.app_name} shutting down")


# ── Create App ────────────────────────────────────────────────
app = FastAPI(
    title=settings.app_name,
    description="AI-powered wedding video editor REST API",
    version="1.0.0",
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None,
    openapi_url="/openapi.json" if settings.debug else None,
    lifespan=lifespan,
)

# ── CORS Middleware ───────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Static uploads (thumbnails, media) ────────────────────────
from app.utils.paths import upload_root

_uploads = upload_root()
_uploads.mkdir(parents=True, exist_ok=True)
(_uploads / "thumbnails").mkdir(parents=True, exist_ok=True)
app.mount(
    "/uploads",
    StaticFiles(directory=str(_uploads), html=True),
    name="uploads",
)

# ── Routers ───────────────────────────────────────────────────
app.include_router(api_router, prefix=settings.api_v1_prefix)


# ── Health Check ──────────────────────────────────────────────
@app.get("/health", tags=["Health"])
async def health_check():
    """Public health check endpoint for load balancer probes."""
    return JSONResponse({"status": "ok", "app": settings.app_name, "env": settings.app_env})


@app.get("/", tags=["Root"])
async def root():
    """API root — redirects to docs in development."""
    return {"message": f"Welcome to {settings.app_name} API", "docs": "/docs"}
