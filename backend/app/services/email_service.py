import asyncio
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr
from urllib.parse import quote

from app.core.config import Settings, settings as default_settings
from app.services.brand_assets import logo_png
from app.services.email_templates import (
    password_reset_email_html,
    password_reset_email_text,
    password_reset_otp_email_html,
    password_reset_otp_email_text,
    verification_otp_email_html,
    verification_otp_email_text,
)


class EmailDeliveryError(Exception):
    """Raised when SMTP delivery fails. The message is safe for clients."""


class EmailService:
    def __init__(self, config: Settings | None = None) -> None:
        self.config = config or default_settings

    @property
    def is_configured(self) -> bool:
        return bool(self.config.smtp_host and self.config.smtp_from_email)

    def _frontend_url(self, path: str, token: str) -> str:
        base = (self.config.frontend_url or "http://localhost:5173").rstrip("/")
        return f"{base}{path}?token={quote(token, safe='')}"

    async def send_verification_otp_email(
        self,
        to_email: str,
        full_name: str,
        code: str,
    ) -> None:
        if not self.is_configured:
            raise EmailDeliveryError("Email delivery is not configured.")
        html = verification_otp_email_html(
            full_name,
            to_email,
            code,
            self.config.email_verification_otp_expire_minutes,
        )
        text = verification_otp_email_text(
            full_name,
            to_email,
            code,
            self.config.email_verification_otp_expire_minutes,
        )
        await asyncio.to_thread(
            self._send_sync,
            to_email,
            "Your V2I Teaser Studio verification code",
            text,
            html,
        )

    async def send_password_reset_otp_email(
        self,
        to_email: str,
        full_name: str,
        code: str,
    ) -> None:
        if not self.is_configured:
            raise EmailDeliveryError("Email delivery is not configured.")
        html = password_reset_otp_email_html(
            full_name,
            code,
            self.config.email_verification_otp_expire_minutes,
        )
        text = password_reset_otp_email_text(
            full_name,
            code,
            self.config.email_verification_otp_expire_minutes,
        )
        await asyncio.to_thread(
            self._send_sync,
            to_email,
            "Reset your V2I Teaser Studio password",
            text,
            html,
        )

    async def send_password_reset_email(
        self,
        to_email: str,
        full_name: str,
        token: str,
    ) -> None:
        if not self.is_configured:
            raise EmailDeliveryError("Email delivery is not configured.")
        reset_url = self._frontend_url("/reset-password", token)
        html = password_reset_email_html(
            full_name,
            reset_url,
            self.config.password_reset_expire_minutes,
        )
        text = password_reset_email_text(
            full_name,
            reset_url,
            self.config.password_reset_expire_minutes,
        )
        await asyncio.to_thread(
            self._send_sync,
            to_email,
            "Reset your V2I Teaser Studio password",
            text,
            html,
        )

    def _build_message(
        self,
        to_email: str,
        subject: str,
        text: str,
        html: str,
    ) -> EmailMessage:
        sender_name = (self.config.smtp_from_name or "V2I Teaser Studio").replace(
            "\r", " "
        ).replace("\n", " ")
        from_email = (self.config.smtp_from_email or "").strip()
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = formataddr((sender_name, from_email))
        message["To"] = to_email
        message.set_content(text)
        message.add_alternative(html, subtype="html")

        html_part = message.get_payload()[1]
        html_part.add_related(
            logo_png(),
            maintype="image",
            subtype="png",
            cid="brand-logo",
            filename="v2i-teaser-studio.png",
        )
        return message

    def _send_sync(self, to_email: str, subject: str, text: str, html: str) -> None:
        if not self.is_configured:
            raise EmailDeliveryError("Email delivery is not configured.")
        message = self._build_message(to_email, subject, text, html)
        context = ssl.create_default_context()
        server: smtplib.SMTP | None = None
        try:
            if self.config.smtp_port == 465:
                server = smtplib.SMTP_SSL(
                    self.config.smtp_host,
                    self.config.smtp_port,
                    timeout=25,
                    context=context,
                )
            else:
                server = smtplib.SMTP(
                    self.config.smtp_host,
                    self.config.smtp_port,
                    timeout=25,
                )
                server.ehlo()
                if self.config.smtp_use_tls:
                    server.starttls(context=context)
                    server.ehlo()
            if self.config.smtp_username:
                server.login(
                    self.config.smtp_username,
                    self.config.smtp_password or "",
                )
            server.send_message(message)
        except (smtplib.SMTPException, OSError, ssl.SSLError) as exc:
            raise EmailDeliveryError(
                "The email could not be delivered. Please try again later."
            ) from exc
        finally:
            if server is not None:
                try:
                    server.quit()
                except (smtplib.SMTPException, OSError):
                    pass