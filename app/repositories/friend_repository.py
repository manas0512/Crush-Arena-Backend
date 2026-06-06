from uuid import UUID

from sqlmodel import or_, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.friend import Friend


class FriendRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_by_user(self, user_id: UUID) -> list[Friend]:
        result = await self.session.exec(
            select(Friend).where(or_(Friend.requester_id == user_id, Friend.addressee_id == user_id))
        )
        return list(result.all())

    async def find_relationship(self, first: UUID, second: UUID) -> Friend | None:
        result = await self.session.exec(
            select(Friend).where(
                or_(
                    (Friend.requester_id == first) & (Friend.addressee_id == second),
                    (Friend.requester_id == second) & (Friend.addressee_id == first),
                )
            )
        )
        return result.first()

    async def get_by_id(self, friend_id: UUID) -> Friend | None:
        return await self.session.get(Friend, friend_id)

    async def add(self, requester_id: UUID, addressee_id: UUID) -> Friend:
        friend = Friend(requester_id=requester_id, addressee_id=addressee_id, status="pending")
        self.session.add(friend)
        await self.session.flush()
        await self.session.refresh(friend)
        return friend

