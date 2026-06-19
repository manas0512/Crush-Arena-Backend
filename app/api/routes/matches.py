from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.dependencies import get_current_user
from app.db.session import get_session
from app.models.user import User
from app.services.match_history_service import MatchHistoryService


router = APIRouter()


class MatchOpponent(BaseModel):
    id: str
    username: str


class MatchHistoryEntry(BaseModel):
    match_id: str
    mode: str
    room_code: str | None = None
    status: str
    result: str
    winner_id: str | None = None
    opponent: MatchOpponent | None = None
    started_at: str | None = None
    ended_at: str | None = None
    turns_taken: int = 0
    damage_dealt: int = 0


class MatchHistoryStats(BaseModel):
    wins: int = 0
    losses: int = 0
    matches: int = 0


class MatchHistoryResponse(BaseModel):
    matches: list[MatchHistoryEntry]
    stats: MatchHistoryStats


@router.get("/recent", response_model=MatchHistoryResponse)
async def recent_matches(
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> MatchHistoryResponse:
    service = MatchHistoryService(session)
    items = await service.recent_for_user(current_user.id)
    stats = await service.stats_for_user(current_user.id)
    return MatchHistoryResponse(
        matches=[MatchHistoryEntry.model_validate(item) for item in items],
        stats=MatchHistoryStats.model_validate(stats),
    )
