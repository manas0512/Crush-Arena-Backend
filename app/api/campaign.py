from typing import Annotated

from fastapi import APIRouter, Depends
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.dependencies import get_current_user
from app.db.session import get_session
from app.models.user import CampaignProgress, User

router = APIRouter(prefix="/api/campaign", tags=["campaign"])

@router.get("/progress", response_model=CampaignProgress)
async def get_campaign_progress(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CampaignProgress:
    progress = await session.get(CampaignProgress, current_user.id)
    if not progress:
        progress = CampaignProgress(user_id=current_user.id, highest_level_unlocked=1, stars_earned=0)
        session.add(progress)
        await session.commit()
        await session.refresh(progress)
    return progress
