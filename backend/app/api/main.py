from fastapi import APIRouter

from app.api.routes import (
    consent,
    health_records,
    items,
    login,
    private,
    profile,
    summary,
    users,
    utils,
)
from app.core.config import settings

api_router = APIRouter()
api_router.include_router(login.router)
api_router.include_router(users.router)
api_router.include_router(utils.router)
api_router.include_router(items.router)
api_router.include_router(consent.router)
api_router.include_router(health_records.router)
api_router.include_router(profile.router)
api_router.include_router(summary.router)
api_router.include_router(summary.public_router)


if settings.FASTAPI_ENV == "development":
    api_router.include_router(private.router)
