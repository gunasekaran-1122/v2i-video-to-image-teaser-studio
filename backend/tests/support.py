"""Shared test helpers and a deterministic email backend."""

from __future__ import annotations

from dataclasses import dataclass

from httpx import AsyncClient

from app.core.dependencies import get_email_service
from app.main import app
from app.services.email_service import EmailDeliveryError

STRONG_PASSWORD = "Str0ng-Password!42"
ALT_PASSWORD = "N3w-Secure-Pass!77"


@dataclass
class SentOtpEmail:
    to: str
    full_name: str
    code: str


@dataclass
class SentEmail:
    to: str
    full_name: str
    token: str


class FakeEmailService:
    is_configured = True

    def __init__(self) -> None:
        self.verification_emails: list[SentOtpEmail] = []
        self.reset_otp_emails: list[SentOtpEmail] = []
        self.reset_emails: list[SentEmail] = []
        self.fail = False

    async def send_verification_otp_email(
        self, to_email: str, full_name: str, code: str
    ) -> None:
        if self.fail:
            raise EmailDeliveryError("simulated delivery failure")
        self.verification_emails.append(SentOtpEmail(to_email, full_name, code))

    async def send_password_reset_otp_email(
        self, to_email: str, full_name: str, code: str
    ) -> None:
        if self.fail:
            raise EmailDeliveryError("simulated delivery failure")
        self.reset_otp_emails.append(SentOtpEmail(to_email, full_name, code))

    async def send_password_reset_email(
        self, to_email: str, full_name: str, token: str
    ) -> None:
        if self.fail:
            raise EmailDeliveryError("simulated delivery failure")
        self.reset_emails.append(SentEmail(to_email, full_name, token))

    def verification_code(self, email: str) -> str:
        for sent in reversed(self.verification_emails):
            if sent.to == email:
                return sent.code
        raise AssertionError(f"No verification email was sent to {email}")

    def reset_code(self, email: str) -> str:
        for sent in reversed(self.reset_otp_emails):
            if sent.to == email:
                return sent.code
        raise AssertionError(f"No password reset code was sent to {email}")

    def reset_token(self, email: str) -> str:
        for sent in reversed(self.reset_emails):
            if sent.to == email:
                return sent.token
        raise AssertionError(f"No reset email was sent to {email}")


def current_fake_email_service() -> FakeEmailService:
    provider = app.dependency_overrides[get_email_service]
    return provider()


async def register(
    client: AsyncClient,
    email: str,
    *,
    password: str = STRONG_PASSWORD,
    full_name: str = "Test Owner",
    photo: tuple[str, bytes, str] | None = None,
):
    if photo is None:
        return await client.post(
            "/api/v1/auth/register",
            json={"email": email, "full_name": full_name, "password": password},
        )
    filename, content, content_type = photo
    return await client.post(
        "/api/v1/auth/register",
        data={
            "email": email,
            "full_name": full_name,
            "password": password,
        },
        files={"profile_photo": (filename, content, content_type)},
    )


async def verify_otp(client: AsyncClient, email: str) -> None:
    code = current_fake_email_service().verification_code(email)
    response = await client.post(
        "/api/v1/auth/verify-otp",
        json={"email": email, "code": code},
    )
    assert response.status_code == 200, response.text


async def register_and_verify(
    client: AsyncClient,
    email: str,
    *,
    password: str = STRONG_PASSWORD,
    full_name: str = "Test Owner",
    photo: tuple[str, bytes, str] | None = None,
):
    response = await register(
        client,
        email,
        password=password,
        full_name=full_name,
        photo=photo,
    )
    assert response.status_code == 201, response.text
    await verify_otp(client, email)
    return response


async def login(
    client: AsyncClient,
    email: str,
    password: str = STRONG_PASSWORD,
):
    return await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )


async def register_verify_login(
    client: AsyncClient,
    email: str,
    *,
    password: str = STRONG_PASSWORD,
    full_name: str = "Test Owner",
) -> dict:
    await register_and_verify(
        client,
        email,
        password=password,
        full_name=full_name,
    )
    response = await login(client, email, password)
    assert response.status_code == 200, response.text
    return response.json()
