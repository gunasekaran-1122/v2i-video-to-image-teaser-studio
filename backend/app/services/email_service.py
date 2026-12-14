
import asyncio
import base64
import json
import logging
from email.utils import formataddr
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from urllib.parse import quote

from app.core.config import Settings, settings as default_settings
from app.services.brand_assets import logo_png
from app.services.email_templates import (
    password_reset_email_html,
    password_reset_email_text,
    verification_otp_email_html,
    verification_otp_email_text,
)

logger = logging.getLogger(__name__)

RESEND_API_URL = "https://api.resend.com/emails"


class EmailDeliveryError(Exception):
    """Raised when email delivery fails. Safe to expose to clients."""


class EmailService:
    def __init__(self, config: Settings | None = None) -> None:
        self.config = config or default_settings

    @property
    def is_configured(self) -> bool:
        return bool(
            self.config.resend_api_key
            and self.config.resend_from_email
        )

    def _frontend_url(self, path: str, token: str) -> str:
        base = (
            self.config.frontend_url or "http://localhost:5173"
        ).rstrip("/")
        return f"{base}{path}?token={quote(token, safe='')}"

    async def send_verification_otp_email(
        self,
        to_email: str,
        full_name: str,
        code: str,
    ) -> None:
        if not self.is_configured:
            raise EmailDeliveryError(
                "Email delivery is not configured."
            )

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

    async def send_password_reset_email(
        self,
        to_email: str,
        full_name: str,
        token: str,
    ) -> None:
        if not self.is_configured:
            raise EmailDeliveryError(
                "Email delivery is not configured."
            )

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

    def _send_sync(
        self,
        to_email: str,
        subject: str,
        text: str,
        html: str,
    ) -> None:
        if not self.is_configured:
            raise EmailDeliveryError(
                "Email delivery is not configured."
            )

        sender_name = (
            self.config.resend_from_name or "V2I Teaser Studio"
        ).replace("\r", " ").replace("\n", " ")

        sender_email = self.config.resend_from_email.strip()

        try:
            logo_base64 = base64.b64encode(
                logo_png()
            ).decode("ascii")

            payload = {
                "from": formataddr((sender_name, sender_email)),
                "to": [to_email],
                "subject": subject,
                "text": text,
                "html": html,
                "attachments": [
                    {
                        "filename": "v2i-teaser-studio.png",
                        "content": logo_base64,
                        "content_type": "image/png",
                        "content_id": "brand-logo",
                    }
                ],
            }

            request = Request(
                RESEND_API_URL,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Authorization": (
                        f"Bearer {self.config.resend_api_key}"
                    ),
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
                method="POST",
            )

            with urlopen(request, timeout=30) as response:
                response_data = json.loads(
                    response.read().decode("utf-8")
                )

            email_id = response_data.get("id")

            if not email_id:
                raise EmailDeliveryError(
                    "Email provider did not confirm delivery."
                )

            logger.info(
                "Email accepted by Resend. Email ID=%s",
                email_id,
            )

        except HTTPError as exc:
            error_body = exc.read().decode(
                "utf-8", errors="replace"
            )
            logger.error(
                "Resend API rejected email. HTTP status=%s Response=%s",
                exc.code,
                error_body[:2000],
            )
            raise EmailDeliveryError(
                "The email could not be delivered. Please try again later."
            ) from exc

        except (URLError, TimeoutError, OSError) as exc:
            logger.exception("Resend API connection failed.")
            raise EmailDeliveryError(
                "The email could not be delivered. Please try again later."
            ) from exc

        except (ValueError, TypeError) as exc:
            logger.exception("Invalid Resend API response or payload.")
            raise EmailDeliveryError(
                "The email could not be delivered. Please try again later."
            ) from exc
