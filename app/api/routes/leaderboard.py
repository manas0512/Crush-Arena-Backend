from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlmodel.ext.asyncio.session import AsyncSession

from app.db.session import get_session
from app.repositories.ranking_repository import RankingRepository
from app.repositories.user_repository import UserRepository
from app.services.player_progression_service import rank_for_rating
from app.utils.player_uid import build_player_uid

router = APIRouter()


class LeaderboardEntry(BaseModel):
    user_id: str
    uid: str
    username: str
    avatar_url: str | None = None
    level: int
    xp: int
    rating: int
    tier: str
    division: int
    rank_label: str
    wins: int
    losses: int


@router.get("", response_model=list[LeaderboardEntry])
async def leaderboard(session: Annotated[AsyncSession, Depends(get_session)]) -> list[LeaderboardEntry]:
    rankings = await RankingRepository(session).top()
    users = await UserRepository(session).get_by_ids([row.user_id for row in rankings])
    users_by_id = {str(user.id): user for user in users}
    return [
        LeaderboardEntry(
            user_id=str(row.user_id),
            uid=build_player_uid(row.user_id),
            username=users_by_id[str(row.user_id)].username if str(row.user_id) in users_by_id else "Unknown",
            avatar_url=users_by_id[str(row.user_id)].avatar_url if str(row.user_id) in users_by_id else None,
            level=row.level,
            xp=row.xp,
            rating=row.rating,
            tier=row.tier,
            division=row.division,
            rank_label=str(rank_for_rating(row.rating)["label"]),
            wins=row.wins,
            losses=row.losses,
        )
        for row in rankings
    ]
