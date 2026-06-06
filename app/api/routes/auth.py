from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, EmailStr, Field
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.oauth import OAuthService
from app.db.session import get_session
from app.models.user import UserPublic
from app.services.auth_service import AuthService

router = APIRouter()


class SignupRequest(BaseModel):
    email: EmailStr
    username: str = Field(min_length=3, max_length=24)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class AuthResponse(BaseModel):
    user: UserPublic
    access_token: str
    refresh_token: str
    token_type: str


class RefreshRequest(BaseModel):
    refresh_token: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    password: str = Field(min_length=8, max_length=128)


class GoogleOAuthRequest(BaseModel):
    id_token: str


@router.post("/signup", response_model=AuthResponse)
async def signup(payload: SignupRequest, session: Annotated[AsyncSession, Depends(get_session)]) -> AuthResponse:
    user, tokens = await AuthService(session).signup(payload.email, payload.username, payload.password)
    return AuthResponse(user=UserPublic.model_validate(user), **tokens.__dict__)


@router.post("/login", response_model=AuthResponse)
async def login(payload: LoginRequest, session: Annotated[AsyncSession, Depends(get_session)]) -> AuthResponse:
    user, tokens = await AuthService(session).login(payload.email, payload.password)
    return AuthResponse(user=UserPublic.model_validate(user), **tokens.__dict__)


@router.post("/guest", response_model=AuthResponse)
async def guest_login(session: Annotated[AsyncSession, Depends(get_session)]) -> AuthResponse:
    user, tokens = await AuthService(session).guest_login()
    return AuthResponse(user=UserPublic.model_validate(user), **tokens.__dict__)


@router.post("/oauth/google", response_model=AuthResponse)
async def google_oauth(
    payload: GoogleOAuthRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AuthResponse:
    profile = await OAuthService().verify_google_id_token(payload.id_token)
    user, tokens = await AuthService(session).oauth_login(profile)
    return AuthResponse(user=UserPublic.model_validate(user), **tokens.__dict__)


@router.post("/refresh")
async def refresh(payload: RefreshRequest, session: Annotated[AsyncSession, Depends(get_session)]) -> dict[str, str]:
    tokens = await AuthService(session).refresh(payload.refresh_token)
    return tokens.__dict__


@router.post("/forgot-password")
async def forgot_password(
    payload: ForgotPasswordRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, str]:
    await AuthService(session).request_password_reset(payload.email)
    return {"status": "ok"}


@router.post("/reset-password")
async def reset_password(
    payload: ResetPasswordRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, str]:
    await AuthService(session).reset_password(payload.token, payload.password)
    return {"status": "ok"}
