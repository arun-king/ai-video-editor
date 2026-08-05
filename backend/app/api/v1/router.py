"""API v1 router — aggregates all endpoint routers."""

from fastapi import APIRouter

from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.projects import router as projects_router
from app.api.v1.endpoints.project_media import router as project_media_router
from app.api.v1.endpoints.uploads import router as uploads_router
from app.api.v1.endpoints.media import router as media_router
from app.api.v1.endpoints.beats import router as beats_router
from app.api.v1.endpoints.scenes import router as scenes_router
from app.api.v1.endpoints.highlights import router as highlights_router
from app.api.v1.endpoints.analysis import router as analysis_router
from app.api.v1.endpoints.styles import router as styles_router
from app.api.v1.endpoints.timeline import router as timeline_router
from app.api.v1.endpoints.render import router as render_router
from app.api.v1.endpoints.event_steps import router as event_steps_router

api_router = APIRouter()

api_router.include_router(auth_router)
api_router.include_router(projects_router)
api_router.include_router(project_media_router)
api_router.include_router(uploads_router)
api_router.include_router(media_router)
api_router.include_router(beats_router)
api_router.include_router(scenes_router)
api_router.include_router(highlights_router)
api_router.include_router(analysis_router)
api_router.include_router(styles_router)
api_router.include_router(timeline_router)
api_router.include_router(render_router)
api_router.include_router(event_steps_router)
