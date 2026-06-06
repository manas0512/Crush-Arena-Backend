import asyncio
import logging
import smtplib
from email.message import EmailMessage
from html import escape

from app.config import get_settings

logger = logging.getLogger(__name__)


class EmailService:
    def __init__(self) -> None:
        self.settings = get_settings()

    async def send_password_reset(self, to_email: str, reset_url: str) -> None:
        subject = "Reset your CrushArena password"
        token = reset_url.rsplit("token=", maxsplit=1)[-1]
        text_body = (
            "You asked to reset your CrushArena password.\n\n"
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
        if not self.settings.smtp_host or not self.settings.smtp_from_email:
            logger.warning("SMTP is not configured. Email to %s was not sent.\n%s", to_email, body)
            return

        await asyncio.to_thread(self._send_email_sync, to_email, subject, body, html_body)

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
