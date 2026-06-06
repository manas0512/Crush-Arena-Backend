from datetime import datetime
from uuid import UUID

from sqlalchemy import JSON, Column
from sqlmodel import Field

from app.models.common import UUIDMixin
from app.models.common import utc_now


class Match(UUIDMixin, table=True):
    __tablename__ = "matches"

    player_one_id: UUID = Field(foreign_key="users.id", index=True)
    player_two_id: UUID | None = Field(default=None, foreign_key="users.id", index=True)
    winner_id: UUID | None = Field(default=None, foreign_key="users.id", index=True)
    status: str = Field(default="pending", index=True)
    mode: str = Field(default="ranked", index=True)
    room_code: str | None = Field(default=None, index=True)
    started_at: datetime | None = None
    ended_at: datetime | None = None
    final_state_json: dict | None = Field(default=None, sa_column=Column(JSON))


class MatchHistory(UUIDMixin, table=True):
    __tablename__ = "match_history"

    match_id: UUID = Field(foreign_key="matches.id", index=True)
    user_id: UUID = Field(foreign_key="users.id", index=True)
    opponent_id: UUID = Field(foreign_key="users.id", index=True)
    result: str = Field(index=True)
    rating_delta: int = Field(default=0)
    damage_dealt: int = Field(default=0)
    highest_combo: int = Field(default=0)
    turns_taken: int = Field(default=0)
    created_at: datetime = Field(default_factory=utc_now)
