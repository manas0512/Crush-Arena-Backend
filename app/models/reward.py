from uuid import UUID
from datetime import date

from sqlalchemy import JSON, Column
from sqlmodel import Field

from app.models.common import TimestampMixin, UUIDMixin


class Reward(UUIDMixin, TimestampMixin, table=True):
    __tablename__ = "rewards"

    key: str = Field(index=True, unique=True)
    reward_type: str = Field(index=True)
    amount: int = Field(default=0)
    cosmetic_id: UUID | None = Field(default=None, foreign_key="cosmetics.id", index=True)
    source: str = Field(index=True)
    metadata_json: dict | None = Field(default=None, sa_column=Column(JSON))


class UserDailyReward(UUIDMixin, TimestampMixin, table=True):
    __tablename__ = "user_daily_rewards"

    user_id: UUID = Field(foreign_key="users.id", index=True, unique=True)
    streak_day: int = Field(default=0)
    last_claimed_date: date | None = Field(default=None, index=True)
