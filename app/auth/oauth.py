from dataclasses import dataclass

import httpx
from fastapi import HTTPException, status

from app.config import get_settings


@dataclass(frozen=True)
class OAuthProfile:
    provider: str
    provider_user_id: str
    email: str
    username: str
    avatar_url: str | None = None


class OAuthService:
    async def verify_google_id_token(self, id_token: str) -> OAuthProfile:
        settings = get_settings()
        if not settings.google_client_id:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Google login is not configured on the server",
            )

        async with httpx.AsyncClient() as client:
            response = await client.get(
                "https://oauth2.googleapis.com/tokeninfo",
                params={"id_token": id_token},
                timeout=10.0,
            )

        if response.status_code != 200:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Google token")

        data = response.json()
        if data.get("aud") != settings.google_client_id:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Google token audience")

        provider_user_id = data.get("sub")
        email = data.get("email")
        if not provider_user_id or not email:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Google account missing required fields")

        username = data.get("name") or email.split("@", maxsplit=1)[0]
        return OAuthProfile(
            provider="google",
            provider_user_id=provider_user_id,
            email=email.lower(),
            username=username[:24],
            avatar_url=data.get("picture"),
        )
