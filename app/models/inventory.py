from datetime import datetime
from uuid import UUID

from sqlmodel import Field

from app.models.common import UUIDMixin
from app.models.common import utc_now


class InventoryItem(UUIDMixin, table=True):
    __tablename__ = "inventory"

    user_id: UUID = Field(foreign_key="users.id", index=True)
    cosmetic_id: UUID = Field(foreign_key="cosmetics.id", index=True)
    acquired_at: datetime = Field(default_factory=utc_now)
    source: str = Field(index=True)
