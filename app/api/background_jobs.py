"""Background job run API."""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_role
from app.models.phase2 import BackgroundJobRun
from app.schemas.common import PaginatedResponse, pagination_params
from app.schemas.phase2 import BackgroundJobRunResponse

router = APIRouter(prefix="/api/background-jobs", tags=["background-jobs"])


@router.get("/runs", response_model=PaginatedResponse[BackgroundJobRunResponse])
async def list_background_job_runs(
    paging: dict = Depends(pagination_params),
    current_user: dict = Depends(require_role("ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    total = len((await db.execute(select(BackgroundJobRun.id))).scalars().all())
    rows = (
        await db.execute(
            select(BackgroundJobRun)
            .order_by(BackgroundJobRun.started_at.desc(), BackgroundJobRun.id.desc())
            .offset(paging["offset"])
            .limit(paging["per_page"])
        )
    ).scalars().all()
    return {
        "items": rows,
        "total": total,
        "page": paging["page"],
        "per_page": paging["per_page"],
    }
