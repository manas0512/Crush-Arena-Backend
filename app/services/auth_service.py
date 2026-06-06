import re
import logging
from dataclasses import dataclass
from datetime import timedelta
from secrets import token_urlsafe
from uuid import uuid4

from fastapi import HTTPException, status
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.jwt import create_access_token, create_refresh_token
from app.auth.jwt import decode_token
from app.auth.oauth import OAuthProfile
from app.auth.password import hash_password, verify_password
from app.config import get_settings
from app.models.ranking import PlayerStats, Ranking
from app.models.common import utc_now
from app.models.user import PasswordResetToken, User
from app.repositories.token_repository import RefreshTokenRepository
from app.repositories.user_repository import UserRepository
from app.services.email_service import EmailService
from app.utils.security import hash_token

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class TokenPair:
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class AuthService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)
        self.tokens = RefreshTokenRepository(session)
        self.settings = get_settings()

    async def signup(self, email: str, username: str, password: str) -> tuple[User, TokenPair]:
        normalized_email = email.lower().strip()
        normalized_username = username.strip()
        if await self.users.get_by_email(normalized_email):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
        if len(normalized_username) < 3 or len(normalized_username) > 24:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Username must be 3-24 characters")
        if await self.users.get_by_username_ci(normalized_username):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already exists try another")

        user = await self.users.add(
            User(
                email=normalized_email,
                username=normalized_username,
                password_hash=hash_password(password),
                auth_provider="email",
            )
        )
        self.session.add(Ranking(user_id=user.id))
        self.session.add(PlayerStats(user_id=user.id))
        tokens = await self._tokens(user)
        await self.session.commit()
        return user, tokens

    async def login(self, email: str, password: str) -> tuple[User, TokenPair]:
        user = await self.users.get_by_email(email.lower())
        if user is None or user.password_hash is None or not verify_password(password, user.password_hash):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
        if not user.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is inactive")
        tokens = await self._tokens(user)
        await self.session.commit()
        return user, tokens

    async def guest_login(self) -> tuple[User, TokenPair]:
        guest_id = uuid4()
        username = await self._unique_username(f"Guest{guest_id.hex[:6]}")
        email = f"guest-{guest_id}@guest.crusharena.local"
        user = await self.users.add(
            User(
                email=email,
                username=username,
                password_hash=None,
                auth_provider="guest",
            )
        )
        self.session.add(Ranking(user_id=user.id))
        self.session.add(PlayerStats(user_id=user.id))
        tokens = await self._tokens(user)
        await self.session.commit()
        return user, tokens

    async def oauth_login(self, profile: OAuthProfile) -> tuple[User, TokenPair]:
        user = await self.users.get_by_provider(profile.provider, profile.provider_user_id)
        if user is None:
            existing = await self.users.get_by_email(profile.email)
            if existing is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="An account with this email already exists. Log in with email instead.",
                )
            username = await self._unique_username("Player")
            user = await self.users.add(
                User(
                    email=profile.email,
                    username=username,
                    password_hash=None,
                    avatar_url=profile.avatar_url,
                    auth_provider=profile.provider,
                    provider_user_id=profile.provider_user_id,
                    needs_username_setup=True,
                )
            )
            self.session.add(Ranking(user_id=user.id))
            self.session.add(PlayerStats(user_id=user.id))
        else:
            has_game_avatar = bool(user.avatar_url and user.avatar_url.startswith("avatar-"))
            if profile.avatar_url and not has_game_avatar and user.avatar_url != profile.avatar_url:
                user.avatar_url = profile.avatar_url
                self.session.add(user)

        if not user.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is inactive")

        tokens = await self._tokens(user)
        await self.session.commit()
        return user, tokens

    async def refresh(self, refresh_token: str) -> TokenPair:
        user_id = decode_token(refresh_token, expected_type="refresh")
        record = await self.tokens.get_active(refresh_token)
        if record is None or record.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
        await self.tokens.revoke(refresh_token)
        user = await self.users.get_by_id(user_id)
        if user is None or not user.is_active:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
        tokens = await self._tokens(user)
        await self.session.commit()
        return tokens

    async def request_password_reset(self, email: str) -> None:
        user = await self.users.get_by_email(email.lower().strip())
        if user is None or user.password_hash is None or not user.is_active:
            return

        token = token_urlsafe(24)
        self.session.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_token(token),
                expires_at=utc_now() + timedelta(minutes=30),
            )
        )
        await self.session.commit()
        reset_url = f"{self.settings.frontend_url.rstrip('/')}/reset-password?token={token}"
        try:
            await EmailService().send_password_reset(user.email, reset_url)
        except Exception as exc:
            logger.exception("Password reset email failed")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Could not send reset email. Please try again later.",
            ) from exc

    async def reset_password(self, token: str, password: str) -> None:
        result = await self.session.exec(
            select(PasswordResetToken).where(
                PasswordResetToken.token_hash == hash_token(token.strip()),
                PasswordResetToken.used_at.is_(None),
                PasswordResetToken.expires_at > utc_now(),
            )
        )
        reset_record = result.first()
        if reset_record is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset link")

        user = await self.users.get_by_id(reset_record.user_id)
        if user is None or not user.is_active:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset link")
        if user.password_hash is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Use Google login for this account")

        user.password_hash = hash_password(password)
        reset_record.used_at = utc_now()
        self.session.add(user)
        self.session.add(reset_record)
        await self.session.commit()

    async def _unique_username(self, preferred: str) -> str:
        base = re.sub(r"[^a-zA-Z0-9_]", "", preferred)[:24] or "Player"
        if len(base) < 3:
            base = f"{base}Player"[:24]
        candidate = base
        suffix = 1
        while await self.users.get_by_username_ci(candidate):
            candidate = f"{base[:20]}{suffix}"
            suffix += 1
        return candidate

    async def _tokens(self, user: User) -> TokenPair:
        refresh_token = create_refresh_token(user.id)
        await self.tokens.store(user.id, refresh_token)
        return TokenPair(access_token=create_access_token(user.id), refresh_token=refresh_token)
