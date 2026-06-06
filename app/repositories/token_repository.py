from datetime import timedelta
from uuid import UUID

from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.config import get_settings
from app.models.common import utc_now
from app.models.user import RefreshToken
from app.utils.security import hash_token


class RefreshTokenRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.settings = get_settings()

    async def store(self, user_id: UUID, refresh_token: str) -> RefreshToken:
        record = RefreshToken(
            user_id=user_id,
            token_hash=hash_token(refresh_token),
            expires_at=utc_now() + timedelta(days=self.settings.refresh_token_expire_days),
        )
        self.session.add(record)
        await self.session.flush()
        return record

    async def get_active(self, refresh_token: str) -> RefreshToken | None:
        result = await self.session.exec(
            select(RefreshToken).where(
                RefreshToken.token_hash == hash_token(refresh_token),
                RefreshToken.revoked_at.is_(None),
                RefreshToken.expires_at > utc_now(),
            )
        )
        return result.first()

    async def revoke(self, refresh_token: str) -> None:
        record = await self.get_active(refresh_token)
        if record:
            record.revoked_at = utc_now()
            self.session.add(record)
