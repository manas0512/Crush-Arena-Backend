from uuid import UUID

from sqlmodel import func, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.user import User
from app.utils.player_uid import build_player_uid


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, user_id: UUID) -> User | None:
        return await self.session.get(User, user_id)

    async def get_by_email(self, email: str) -> User | None:
        result = await self.session.exec(select(User).where(User.email == email))
        return result.first()

    async def get_by_username(self, username: str) -> User | None:
        result = await self.session.exec(select(User).where(User.username == username))
        return result.first()

    async def get_by_username_ci(self, username: str) -> User | None:
        result = await self.session.exec(select(User).where(func.lower(User.username) == username.lower()))
        return result.first()

    async def get_by_ids(self, user_ids: list[UUID]) -> list[User]:
        if not user_ids:
            return []
        result = await self.session.exec(select(User).where(User.id.in_(user_ids)))
        return list(result.all())

    async def resolve_by_username_or_uid(self, query: str) -> User | None:
        clean_query = query.strip()
        if not clean_query:
            return None

        by_username = await self.get_by_username_ci(clean_query)
        if by_username is not None:
            return by_username

        users = await self.session.exec(select(User).limit(500))
        normalized = clean_query.upper().replace("-", "")
        for user in users.all():
            uid = build_player_uid(user.id).upper().replace("-", "")
            if normalized in uid:
                return user
        return None

    async def search_username_or_uid(self, query: str, limit: int = 20) -> list[User]:
        clean_query = query.strip()
        if not clean_query:
            return []

        result = await self.session.exec(select(User).where(func.lower(User.username).contains(clean_query.lower())).limit(limit))
        users = list(result.all())
        if len(users) >= limit:
            return users

        seen = {user.id for user in users}
        all_users = await self.session.exec(select(User).limit(500))
        normalized = clean_query.upper().replace("-", "")
        for user in all_users.all():
            if user.id in seen:
                continue
            uid = build_player_uid(user.id).upper().replace("-", "")
            if normalized in uid:
                users.append(user)
                seen.add(user.id)
                if len(users) >= limit:
                    break
        return users

    async def get_by_provider(self, auth_provider: str, provider_user_id: str) -> User | None:
        result = await self.session.exec(
            select(User).where(
                User.auth_provider == auth_provider,
                User.provider_user_id == provider_user_id,
            )
        )
        return result.first()

    async def add(self, user: User) -> User:
        self.session.add(user)
        await self.session.flush()
        await self.session.refresh(user)
        return user

