from typing import Annotated

from fastapi import APIRouter, Depends
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.dependencies import get_current_user
from app.db.session import get_session
from app.models.user import User
from app.services.daily_reward_service import DailyRewardService

router = APIRouter()


@router.get("/daily")
async def daily_rewards(
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict:
    return await DailyRewardService(session).status_for_user(current_user.id)


@router.post("/daily/claim")
async def claim_daily_reward(
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict:
    return await DailyRewardService(session).claim_for_user(current_user.id)
