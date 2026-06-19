import asyncio
import base64
import logging
import smtplib
from email.message import EmailMessage
from html import escape
from typing import Any

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)


class EmailService:
    def __init__(self) -> None:
        self.settings = get_settings()

    async def send_password_reset(self, to_email: str, reset_url: str) -> None:
        subject = "Reset your Crush Arena password"
        token = reset_url.rsplit("token=", maxsplit=1)[-1]
        text_body = (
            "You asked to reset your Crush Arena password.\n\n"
            f"Reset your password: {reset_url}\n\n"
            "If the link does not work, copy and paste this reset token:\n"
            f"{token}\n\n"
            "This link expires in 30 minutes. If you did not request this, you can ignore this email."
        )
        html_body = f"""
        <div style="font-family: Arial, sans-serif; color: #111827; line-height: 1.5;">
          <h2>Password reset request</h2>
          <p>Click the link below to create a new password:</p>
          <p><a href="{escape(reset_url)}">Reset your password</a></p>
          <p>If the button does not work, copy and paste this reset token:</p>
          <p style="font-weight: 700; word-break: break-all;">{escape(token)}</p>
          <p>This token expires in 30 minutes. If you did not request this, you can ignore this email.</p>
        </div>
        """
        await self.send_email(to_email, subject, text_body, html_body)

    async def send_email(self, to_email: str, subject: str, body: str, html_body: str | None = None) -> None:
        if self.settings.gmail_refresh_token:
            try:
                await self._send_gmail_api_email(to_email, subject, body, html_body)
                return
            except GmailTokenRefreshError as exc:
                if not self._is_smtp_configured:
                    raise
                logger.warning("Gmail API token refresh failed (%s); falling back to SMTP for %s", exc.reason, to_email)
            except Exception:
                if not self._is_smtp_configured:
                    raise
                logger.warning("Gmail API email failed; falling back to SMTP for %s", to_email, exc_info=True)

        if not self._is_smtp_configured:
            logger.warning("SMTP is not configured. Email to %s was not sent.\n%s", to_email, body)
            return

        await asyncio.to_thread(self._send_email_sync, to_email, subject, body, html_body)

    @property
    def _is_smtp_configured(self) -> bool:
        return bool(self.settings.smtp_host and self.settings.smtp_from_email)

    def _send_email_sync(self, to_email: str, subject: str, body: str, html_body: str | None = None) -> None:
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = f"{self.settings.smtp_from_name} <{self.settings.smtp_from_email}>"
        message["To"] = to_email
        message.set_content(body)
        if html_body:
            message.add_alternative(html_body, subtype="html")

        with smtplib.SMTP(self.settings.smtp_host, self.settings.smtp_port, timeout=15) as smtp:
            if self.settings.smtp_use_tls:
                smtp.starttls()
            if self.settings.smtp_username:
                smtp.login(self.settings.smtp_username, self.settings.smtp_password)
            smtp.send_message(message)

    async def _send_gmail_api_email(self, to_email: str, subject: str, body: str, html_body: str | None) -> None:
        from_email = (self.settings.gmail_from_email or self.settings.smtp_from_email).strip()
        if not from_email:
            logger.warning("Gmail API is configured without a sender address. Email to %s was not sent.", to_email)
            return

        access_token = await self._get_gmail_access_token()
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = f"{self.settings.smtp_from_name} <{from_email}>"
        message["To"] = to_email
        message.set_content(body)
        if html_body:
            message.add_alternative(html_body, subtype="html")

        raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode("utf-8").rstrip("=")
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(
                "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json",
                },
                json={"raw": raw_message},
            )
        response.raise_for_status()

    async def _get_gmail_access_token(self) -> str:
        client_id = self.settings.gmail_client_id.strip()
        client_secret = self.settings.gmail_client_secret.strip()
        refresh_token = self.settings.gmail_refresh_token.strip()
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "refresh_token": refresh_token,
                    "grant_type": "refresh_token",
                },
            )
        if response.is_error:
            raise GmailTokenRefreshError(response.status_code, response.text, _gmail_error_reason(response))
        access_token = response.json().get("access_token")
        if not access_token:
            raise RuntimeError("Gmail API did not return an access token")
        return str(access_token)


class GmailTokenRefreshError(RuntimeError):
    def __init__(self, status_code: int, body: str, reason: str) -> None:
        super().__init__(f"Gmail token refresh failed with status {status_code}: {body}")
        self.status_code = status_code
        self.body = body
        self.reason = reason


def _gmail_error_reason(response: httpx.Response) -> str:
    try:
        body: dict[str, Any] = response.json()
    except ValueError:
        return f"HTTP {response.status_code}"
    error = body.get("error")
    description = body.get("error_description")
    if error and description:
        return f"{error}: {description}"
    if error:
        return str(error)
    return f"HTTP {response.status_code}"
