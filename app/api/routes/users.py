from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.dependencies import get_current_user
from app.db.session import get_session
from app.models.ranking import PlayerStats
from app.models.user import User, UserPublic
from app.repositories.ranking_repository import RankingRepository
from app.repositories.user_repository import UserRepository
from app.services.player_progression_service import rank_for_rating

router = APIRouter()


class UserProfile(UserPublic):
    level: int
    xp: int
    rating: int
    tier: str
    division: int
    rank_label: str
    wins: int
    losses: int


class UsernameSetupRequest(BaseModel):
    username: str = Field(min_length=3, max_length=24)


class AvatarUpdateRequest(BaseModel):
    avatar_url: str = Field(min_length=1, max_length=64)


@router.get("/me", response_model=UserProfile)
async def me(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> UserProfile:
    ranking = await RankingRepository(session).get_by_user_id(current_user.id)
    stats_result = await session.exec(select(PlayerStats).where(PlayerStats.user_id == current_user.id))
    stats = stats_result.first()
    public_user = UserPublic.model_validate(current_user)
    rating = ranking.rating if ranking else 0
    rank = rank_for_rating(rating)
    return UserProfile(
        **public_user.model_dump(exclude={"uid"}),
        level=ranking.level if ranking else 1,
        xp=ranking.xp if ranking else 0,
        rating=rating,
        tier=str(rank["tier"]),
        division=int(rank["division"]),
        rank_label=str(rank["label"]),
        wins=stats.total_wins if stats else (ranking.wins if ranking else 0),
        losses=stats.total_losses if stats else (ranking.losses if ranking else 0),
    )


@router.post("/me/username", response_model=UserPublic)
async def set_game_username(
    payload: UsernameSetupRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> UserPublic:
    normalized_username = payload.username.strip()
    existing = await UserRepository(session).get_by_username_ci(normalized_username)
    if existing is not None and existing.id != current_user.id:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already taken")

    current_user.username = normalized_username
    current_user.needs_username_setup = False
    session.add(current_user)
    await session.commit()
    await session.refresh(current_user)
    return UserPublic.model_validate(current_user)


@router.post("/me/avatar", response_model=UserPublic)
async def set_avatar(
    payload: AvatarUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> UserPublic:
    if payload.avatar_url not in {"avatar-1", "avatar-2", "avatar-3", "avatar-4"}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported avatar")

    current_user.avatar_url = payload.avatar_url
    session.add(current_user)
    await session.commit()
    await session.refresh(current_user)
    return UserPublic.model_validate(current_user)
