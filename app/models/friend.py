from uuid import UUID

from sqlmodel import Field

from app.models.common import TimestampMixin, UUIDMixin


class Friend(UUIDMixin, TimestampMixin, table=True):
    __tablename__ = "friends"

    requester_id: UUID = Field(foreign_key="users.id", index=True)
    addressee_id: UUID = Field(foreign_key="users.id", index=True)
    status: str = Field(default="pending", index=True)

