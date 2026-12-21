from fastapi import APIRouter

from app.api.auth import router as auth_router
from app.api.chatbots import router as chatbots_router
from app.api.queries import router as queries_router
from app.api.satisfaction import router as satisfaction_router
from app.api.settings import router as settings_router
from app.api.users import router as users_router
from app.api.widget_origins import router as widget_origins_router
from app.api.widget_settings import router as widget_settings_router
from app.schemas.health import HealthResponse

router = APIRouter()
router.include_router(auth_router)
router.include_router(chatbots_router)
router.include_router(queries_router)
router.include_router(satisfaction_router)
router.include_router(settings_router)
router.include_router(users_router)
router.include_router(widget_origins_router)
router.include_router(widget_settings_router)


@router.get("/health", response_model=HealthResponse, tags=["health"])
def get_health() -> HealthResponse:
    return HealthResponse()
