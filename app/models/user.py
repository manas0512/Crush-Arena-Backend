from datetime import datetime
from uuid import UUID

from pydantic import computed_field
from sqlmodel import Field, SQLModel

from app.models.common import TimestampMixin, UUIDMixin
from app.models.common import utc_now
from app.utils.player_uid import build_player_uid


class User(UUIDMixin, TimestampMixin, table=True):
    __tablename__ = "users"

    email: str = Field(index=True, unique=True, nullable=False)
    username: str = Field(index=True, unique=True, nullable=False)
    password_hash: str | None = Field(default=None)
    avatar_url: str | None = None
    auth_provider: str = Field(default="email", index=True)
    provider_user_id: str | None = Field(default=None, index=True)
    is_active: bool = Field(default=True)
    needs_username_setup: bool = Field(default=False)


class RefreshToken(UUIDMixin, table=True):
    __tablename__ = "refresh_tokens"

    user_id: UUID = Field(foreign_key="users.id", index=True)
    token_hash: str = Field(nullable=False)
    expires_at: datetime = Field(nullable=False)
    revoked_at: datetime | None = None
    created_at: datetime = Field(default_factory=utc_now, nullable=False)


class PasswordResetToken(UUIDMixin, table=True):
    __tablename__ = "password_reset_tokens"

    user_id: UUID = Field(foreign_key="users.id", index=True)
    token_hash: str = Field(nullable=False, index=True)
    expires_at: datetime = Field(nullable=False)
    used_at: datetime | None = None
    created_at: datetime = Field(default_factory=utc_now, nullable=False)


class UserPublic(SQLModel):
    id: UUID
    email: str
    username: str
    avatar_url: str | None = None
    needs_username_setup: bool = False

    @computed_field
    @property
    def uid(self) -> str:
        return build_player_uid(self.id)

class CampaignProgress(SQLModel, table=True):
    __tablename__ = "campaign_progress"

    user_id: UUID = Field(foreign_key="users.id", primary_key=True)
    highest_level_unlocked: int = Field(default=1)
    stars_earned: int = Field(default=0)
