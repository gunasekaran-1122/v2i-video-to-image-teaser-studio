from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import require_role
from app.db.database import get_db
from app.models.user import User
from app.schemas.analytics import AnalyticsResponse
from app.services.admin_analytics_service import AdminAnalyticsService

router = APIRouter(prefix="/admin/analytics", tags=["admin analytics"])
admin_only = require_role("admin")


@router.get("", response_model=AnalyticsResponse)
async def analytics_overview(
    days: int = Query(default=30, ge=1, le=365),
    _admin: User = Depends(admin_only),
    db: AsyncSession = Depends(get_db),
) -> AnalyticsResponse:
    return await AdminAnalyticsService(db).overview(days)
