from uuid import UUID

from sqlmodel import Field

from app.models.common import TimestampMixin, UUIDMixin


class Ranking(UUIDMixin, TimestampMixin, table=True):
    __tablename__ = "rankings"

    user_id: UUID = Field(foreign_key="users.id", index=True, unique=True)
    rating: int = Field(default=0, index=True)
    xp: int = Field(default=0, index=True)
    level: int = Field(default=1, index=True)
    tier: str = Field(default="Pearl", index=True)
    division: int = Field(default=1)
    wins: int = Field(default=0)
    losses: int = Field(default=0)
    win_streak: int = Field(default=0)
    tier_protection_matches: int = Field(default=0)
    season_id: str = Field(default="season-1", index=True)


class PlayerStats(UUIDMixin, TimestampMixin, table=True):
    __tablename__ = "player_stats"

    user_id: UUID = Field(foreign_key="users.id", index=True, unique=True)
    total_matches: int = Field(default=0)
    total_wins: int = Field(default=0)
    total_losses: int = Field(default=0)
    total_damage_dealt: int = Field(default=0)
    highest_combo: int = Field(default=0)
    gems_crushed: int = Field(default=0)
    powers_used: int = Field(default=0)
    playtime_seconds: int = Field(default=0)
