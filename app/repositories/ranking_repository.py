from uuid import UUID

from sqlmodel import desc, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.ranking import Ranking


class RankingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def top(self, limit: int = 100) -> list[Ranking]:
        result = await self.session.exec(select(Ranking).order_by(desc(Ranking.rating), desc(Ranking.level)).limit(limit))
        return list(result.all())

    async def get_by_user_id(self, user_id: UUID) -> Ranking | None:
        result = await self.session.exec(select(Ranking).where(Ranking.user_id == user_id))
        return result.first()
