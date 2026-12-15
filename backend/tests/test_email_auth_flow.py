import hashlib
import socket
import socketserver
import threading
from datetime import datetime, timedelta, timezone
from email import policy
from email.parser import BytesParser
from io import BytesIO

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from PIL import Image
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app import models  # noqa: F401
from app.core.config import Settings, settings
from app.core.security import create_access_token, hash_otp, hash_password
from app.db.base import Base
from app.db.database import get_db
from app.main import app
from app.models.password_reset_token import PasswordResetToken
from app.models.pending_registration import PendingRegistration
from app.models.pending_registration_otp import PendingRegistrationOtp
from app.models.user import User
from app.repositories.auth_repository import AuthRepository
from app.services.auth_service import AuthService
from app.services.email_service import EmailService
from app.services.storage_service import StorageService
from tests.support import (
    ALT_PASSWORD,
    STRONG_PASSWORD,
    login,
    register,
    register_and_verify,
    register_verify_login,
    verify_otp,
)


@pytest_asyncio.fixture
async def auth_db(tmp_path, monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async def override_db():
        async with session_factory() as session:
            yield session

    monkeypatch.setattr(settings, "storage_root", tmp_path / "storage")
    app.dependency_overrides[get_db] = override_db
    try:
        yield session_factory
    finally:
        app.dependency_overrides.clear()
        await engine.dispose()


def image_bytes(
    fmt: str,
    size: tuple[int, int] = (240, 240),
    colour=(40, 120, 220, 255),
) -> bytes:
    buffer = BytesIO()
    Image.new("RGBA", size, colour).save(buffer, format=fmt)
    return buffer.getvalue()


def png_bytes(size: tuple[int, int] = (240, 240), colour=(40, 120, 220, 255)) -> bytes:
    return image_bytes("PNG", size, colour)


@pytest.mark.asyncio
async def test_registration_photo_upload_replace_and_delete(auth_db, tmp_path) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await register(
            client,
            "photo@example.com",
            photo=("avatar.png", png_bytes(), "image/png"),
        )
        assert response.status_code == 201, response.text
        async with auth_db() as db:
            assert (await db.execute(select(User))).scalars().all() == []
            pending = (await db.execute(select(PendingRegistration))).scalar_one()
            assert pending.profile_photo.startswith("avatars/")
            first_key = pending.profile_photo
        first_path = StorageService().resolve(first_key)
        assert first_path.is_file()

        blocked = await login(client, "photo@example.com")
        assert blocked.status_code == 403

        await verify_otp(client, "photo@example.com")
        tokens = (await login(client, "photo@example.com")).json()
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}

        avatar = await client.get("/api/v1/users/me/photo", headers=headers)
        assert avatar.status_code == 200
        assert avatar.headers["content-type"] == "image/jpeg"
        assert avatar.content.startswith(b"\xff\xd8")

        me = await client.get("/api/v1/users/me", headers=headers)
        assert me.status_code == 200
        assert me.json()["is_email_verified"] is True

        replaced = await client.post(
            "/api/v1/users/me/photo",
            headers=headers,
            files={
                "photo": (
                    "new.webp",
                    image_bytes("WEBP", (320, 200)),
                    "image/webp",
                )
            },
        )
        assert replaced.status_code == 200, replaced.text
        second_key = replaced.json()["profile_photo"]
        assert second_key != first_key
        assert not first_path.exists()
        assert StorageService().resolve(second_key).is_file()

        invalid = await client.post(
            "/api/v1/users/me/photo",
            headers=headers,
            files={"photo": ("note.txt", b"not an image", "text/plain")},
        )
        assert invalid.status_code == 422

        deleted = await client.delete("/api/v1/users/me/photo", headers=headers)
        assert deleted.status_code == 200
        assert deleted.json()["profile_photo"] is None
        assert not StorageService().resolve(second_key).exists()

        missing = await client.get("/api/v1/users/me/photo", headers=headers)
        assert missing.status_code == 404


@pytest.mark.asyncio
async def test_unverified_access_token_is_rejected(auth_db) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Legacy accounts created before pending registrations may still be
        # unverified; their access tokens must stay blocked.
        async with auth_db() as db:
            roles = await AuthRepository(db).ensure_roles()
            user = User(
                role_id=roles["user"].id,
                email="unverified@example.com",
                full_name="Unverified Owner",
                hashed_password=hash_password(STRONG_PASSWORD),
                is_active=True,
                is_email_verified=False,
            )
            db.add(user)
            await db.commit()
            await db.refresh(user)
            user_id = user.id

        token, _ = create_access_token(user_id)
        response = await client.get(
            "/api/v1/users/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 403
        assert "verify your email" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_verification_otps_are_hashed_and_expire(
    auth_db,
    fake_email_service,
) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        registered = await register(client, "expiry@example.com")
        assert registered.status_code == 201
        code = fake_email_service.verification_code("expiry@example.com")
        assert len(code) == 6 and code.isdigit()

        async with auth_db() as db:
            stored = (
                await db.execute(select(PendingRegistrationOtp))
            ).scalar_one()
            assert stored.code_hash != code
            assert stored.code_hash == hash_otp(
                stored.pending_registration_id, code
            )
            assert stored.attempts == 0
            stored.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
            await db.commit()

        expired = await client.post(
            "/api/v1/auth/verify-otp",
            json={"email": "expiry@example.com", "code": code},
        )
        assert expired.status_code == 410
        assert expired.json()["code"] == "verification_code_expired"

        await register(client, "wrong@example.com")
        wrong_code = "000000"
        if fake_email_service.verification_code("wrong@example.com") == wrong_code:
            wrong_code = "111111"
        invalid = await client.post(
            "/api/v1/auth/verify-otp",
            json={"email": "wrong@example.com", "code": wrong_code},
        )
        assert invalid.status_code == 400
        assert invalid.json()["code"] == "invalid_verification_code"
        assert "remaining" in invalid.json()["detail"].lower()

        malformed = await client.post(
            "/api/v1/auth/verify-otp",
            json={"email": "wrong@example.com", "code": "x"},
        )
        assert malformed.status_code == 422


@pytest.mark.asyncio
async def test_resend_cooldown_and_otp_rotation(
    auth_db, fake_email_service, monkeypatch
) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        await register(client, "resend@example.com")
        first_code = fake_email_service.verification_code("resend@example.com")

        too_soon = await client.post(
            "/api/v1/auth/verify-otp/resend",
            json={"email": "resend@example.com"},
        )
        assert too_soon.status_code == 429
        assert too_soon.json()["code"] == "resend_cooldown"
        assert too_soon.json()["retry_after"] > 0

        monkeypatch.setattr(settings, "email_verification_resend_cooldown_seconds", 0)
        resent = await client.post(
            "/api/v1/auth/verify-otp/resend",
            json={"email": "resend@example.com"},
        )
        assert resent.status_code == 200
        assert resent.json()["verification_email_sent"] is True
        second_code = fake_email_service.verification_code("resend@example.com")
        assert second_code != first_code

        old_code = await client.post(
            "/api/v1/auth/verify-otp",
            json={"email": "resend@example.com", "code": first_code},
        )
        assert old_code.status_code == 409
        assert old_code.json()["code"] == "verification_code_used"

        current = await client.post(
            "/api/v1/auth/verify-otp",
            json={"email": "resend@example.com", "code": second_code},
        )
        assert current.status_code == 200
        assert current.json()["already_verified"] is False

        # Replaying a code after the account is verified is harmless.
        replayed = await client.post(
            "/api/v1/auth/verify-otp",
            json={"email": "resend@example.com", "code": first_code},
        )
        assert replayed.status_code == 200
        assert replayed.json()["already_verified"] is True

        already = await client.post(
            "/api/v1/auth/verify-otp/resend",
            json={"email": "resend@example.com"},
        )
        assert already.status_code == 400
        assert already.json()["code"] == "email_already_verified"

        unknown = await client.post(
            "/api/v1/auth/verify-otp/resend",
            json={"email": "unknown@example.com"},
        )
        assert unknown.status_code == 200
        assert unknown.json()["verification_email_sent"] is False


@pytest.mark.asyncio
async def test_otp_brute_force_limit_requires_a_new_code(
    auth_db,
    fake_email_service,
    monkeypatch,
) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        await register(client, "brute@example.com")
        correct = fake_email_service.verification_code("brute@example.com")
        wrong = "000000" if correct != "000000" else "111111"

        for attempt in range(1, 5):
            response = await client.post(
                "/api/v1/auth/verify-otp",
                json={"email": "brute@example.com", "code": wrong},
            )
            assert response.status_code == 400
            assert response.json()["code"] == "invalid_verification_code"
            assert f"{5 - attempt} attempt" in response.json()["detail"]

        exhausted = await client.post(
            "/api/v1/auth/verify-otp",
            json={"email": "brute@example.com", "code": wrong},
        )
        assert exhausted.status_code == 429
        assert exhausted.json()["code"] == "verification_attempts_exceeded"

        correct_after_limit = await client.post(
            "/api/v1/auth/verify-otp",
            json={"email": "brute@example.com", "code": correct},
        )
        assert correct_after_limit.status_code == 429
        assert correct_after_limit.json()["code"] == "verification_attempts_exceeded"

        monkeypatch.setattr(settings, "email_verification_resend_cooldown_seconds", 0)
        resent = await client.post(
            "/api/v1/auth/verify-otp/resend",
            json={"email": "brute@example.com"},
        )
        assert resent.status_code == 200
        fresh = fake_email_service.verification_code("brute@example.com")
        verified = await client.post(
            "/api/v1/auth/verify-otp",
            json={"email": "brute@example.com", "code": fresh},
        )
        assert verified.status_code == 200, verified.text


@pytest.mark.asyncio
async def test_forgot_password_reset_revokes_sessions_and_old_password(
    auth_db,
    fake_email_service,
) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        tokens = await register_verify_login(client, "reset@example.com")
        old_refresh = tokens["refresh_token"]

        generic = await client.post(
            "/api/v1/auth/forgot-password",
            json={"email": "reset@example.com"},
        )
        assert generic.status_code == 200

        # The token-based reset endpoint is still supported. /forgot-password
        # now delivers an OTP, so issue the legacy token directly.
        async with auth_db() as db:
            await AuthService(db, fake_email_service).request_password_reset(
                "reset@example.com"
            )
        raw_token = fake_email_service.reset_token("reset@example.com")

        async with auth_db() as db:
            stored = (await db.execute(select(PasswordResetToken))).scalar_one()
            assert stored.token_hash != raw_token
            assert stored.token_hash == hashlib.sha256(raw_token.encode()).hexdigest()

        weak = await client.post(
            "/api/v1/auth/reset-password",
            json={"token": raw_token, "new_password": "short"},
        )
        assert weak.status_code == 422

        reset = await client.post(
            "/api/v1/auth/reset-password",
            json={"token": raw_token, "new_password": ALT_PASSWORD},
        )
        assert reset.status_code == 200, reset.text

        reuse = await client.post(
            "/api/v1/auth/reset-password",
            json={"token": raw_token, "new_password": ALT_PASSWORD},
        )
        assert reuse.status_code == 409
        assert reuse.json()["code"] == "reset_token_used"

        old_login = await login(client, "reset@example.com", STRONG_PASSWORD)
        assert old_login.status_code == 401
        new_login = await login(client, "reset@example.com", ALT_PASSWORD)
        assert new_login.status_code == 200

        revoked_refresh = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": old_refresh},
        )
        assert revoked_refresh.status_code == 401

        unknown = await client.post(
            "/api/v1/auth/forgot-password",
            json={"email": "nobody@example.com"},
        )
        assert unknown.status_code == 200
        assert unknown.json()["message"] == generic.json()["message"]


@pytest.mark.asyncio
async def test_expired_and_invalid_reset_tokens(auth_db, fake_email_service) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        await register_and_verify(client, "reset-expiry@example.com")
        async with auth_db() as db:
            await AuthService(db, fake_email_service).request_password_reset(
                "reset-expiry@example.com"
            )
        raw_token = fake_email_service.reset_token("reset-expiry@example.com")

        async with auth_db() as db:
            await db.execute(
                update(PasswordResetToken).values(
                    expires_at=datetime.now(timezone.utc) - timedelta(minutes=1)
                )
            )
            await db.commit()

        expired = await client.post(
            "/api/v1/auth/reset-password",
            json={"token": raw_token, "new_password": ALT_PASSWORD},
        )
        assert expired.status_code == 410
        assert expired.json()["code"] == "reset_token_expired"

        invalid = await client.post(
            "/api/v1/auth/reset-password",
            json={"token": "y" * 43, "new_password": ALT_PASSWORD},
        )
        assert invalid.status_code == 400
        assert invalid.json()["code"] == "invalid_reset_token"

        malformed = await client.post(
            "/api/v1/auth/reset-password",
            json={"token": "y", "new_password": ALT_PASSWORD},
        )
        assert malformed.status_code == 400
        assert malformed.json()["code"] == "invalid_reset_token"


@pytest.mark.asyncio
async def test_registration_rolls_back_when_email_delivery_fails(
    auth_db,
    fake_email_service,
) -> None:
    fake_email_service.fail = True
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        failed = await register(client, "smtp-down@example.com")
        assert failed.status_code == 502
        assert failed.json()["code"] == "email_delivery_failed"

        async with auth_db() as db:
            users = (await db.execute(select(User))).scalars().all()
            pending = (
                await db.execute(select(PendingRegistration))
            ).scalars().all()
            assert users == []
            assert pending == []

        fake_email_service.fail = False
        retried = await register(client, "smtp-down@example.com")
        assert retried.status_code == 201


@pytest.mark.asyncio
async def test_login_rate_limit(auth_db) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        await register_and_verify(client, "rate@example.com")
        for _ in range(10):
            response = await login(client, "rate@example.com", "Wrong-Password!1")
            assert response.status_code == 401
        limited = await login(client, "rate@example.com", STRONG_PASSWORD)
        assert limited.status_code == 429
        assert limited.json()["code"] == "rate_limited"


# --------------------------------------------------------------------- SMTP


class _SMTPHandler(socketserver.StreamRequestHandler):
    def handle(self) -> None:
        self.wfile.write(b"220 localhost ESMTP\r\n")
        in_data = False
        buffer: list[bytes] = []
        while True:
            line = self.rfile.readline()
            if not line:
                return
            if in_data:
                if line in (b".\r\n", b".\n"):
                    self.server.messages.append(b"".join(buffer))  # type: ignore[attr-defined]
                    buffer = []
                    in_data = False
                    self.wfile.write(b"250 OK\r\n")
                else:
                    buffer.append(line[1:] if line.startswith(b"..") else line)
                continue
            command = line.decode("utf-8", "replace").strip().upper()
            if command.startswith("EHLO"):
                self.wfile.write(b"250-localhost\r\n250-8BITMIME\r\n250 OK\r\n")
            elif command.startswith("HELO"):
                self.wfile.write(b"250 localhost\r\n")
            elif command.startswith(("MAIL FROM", "RCPT TO", "RSET", "NOOP")):
                self.wfile.write(b"250 OK\r\n")
            elif command == "DATA":
                self.wfile.write(b"354 End data with <CR><LF>.<CR><LF>\r\n")
                in_data = True
            elif command == "QUIT":
                self.wfile.write(b"221 Bye\r\n")
                return
            else:
                self.wfile.write(b"250 OK\r\n")


class _SMTPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


@pytest.fixture
def smtp_server():
    server = _SMTPServer(("127.0.0.1", 0), _SMTPHandler)
    server.messages = []  # type: ignore[attr-defined]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@pytest.mark.asyncio
async def test_real_smtp_delivery_contains_branded_html(smtp_server) -> None:
    config = Settings(
        smtp_host="127.0.0.1",
        smtp_port=smtp_server.server_address[1],
        smtp_username=None,
        smtp_password=None,
        smtp_from_email="no-reply@v2i.test",
        smtp_from_name="V2I Teaser Studio",
        smtp_use_tls=False,
        frontend_url="http://localhost:5173",
    )
    service = EmailService(config)
    assert service.is_configured

    await service.send_verification_otp_email(
        "recipient@example.com",
        "Test Recipient",
        "048213",
    )
    await service.send_password_reset_email(
        "recipient@example.com",
        "Test Recipient",
        "reset-raw-token",
    )
    await service.send_password_reset_otp_email(
        "recipient@example.com",
        "Test Recipient",
        "731904",
    )

    assert len(smtp_server.messages) == 3
    verification = BytesParser(policy=policy.default).parsebytes(
        smtp_server.messages[0]
    )
    reset = BytesParser(policy=policy.default).parsebytes(smtp_server.messages[1])
    reset_otp = BytesParser(policy=policy.default).parsebytes(
        smtp_server.messages[2]
    )

    verify_html = verification.get_body(preferencelist=("html",)).get_content()
    verify_text = verification.get_body(preferencelist=("plain",)).get_content()
    assert verification["Subject"] == "Your V2I Teaser Studio verification code"
    assert verification["To"] == "recipient@example.com"
    assert "048213" in verify_html
    assert "048213" in verify_text
    assert "Your verification code" in verify_html
    assert "expires in" in verify_html
    assert "verify-email?token=" not in verify_html
    assert "verify-email?token=" not in verify_text
    assert "V2I Teaser Studio" in verify_html
    assert any(
        part.get_content_type() == "image/png" for part in verification.walk()
    )

    reset_html = reset.get_body(preferencelist=("html",)).get_content()
    reset_text = reset.get_body(preferencelist=("plain",)).get_content()
    assert reset["Subject"] == "Reset your V2I Teaser Studio password"
    assert "http://localhost:5173/reset-password?token=reset-raw-token" in reset_html
    assert "http://localhost:5173/reset-password?token=reset-raw-token" in reset_text
    assert "Reset Password" in reset_html
    assert "Security notice" in reset_html
    assert any(part.get_content_type() == "image/png" for part in reset.walk())

    otp_html = reset_otp.get_body(preferencelist=("html",)).get_content()
    otp_text = reset_otp.get_body(preferencelist=("plain",)).get_content()
    assert reset_otp["Subject"] == "Reset your V2I Teaser Studio password"
    assert "731904" in otp_html
    assert "731904" in otp_text
    assert "password reset code" in otp_html.lower()
    assert "verification code" not in otp_html.lower()
    assert "expires in" in otp_html
    assert any(part.get_content_type() == "image/png" for part in reset_otp.walk())


@pytest.mark.asyncio
async def test_smtp_delivery_failure_is_reported() -> None:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    config = Settings(
        smtp_host="127.0.0.1",
        smtp_port=port,
        smtp_from_email="no-reply@v2i.test",
        smtp_use_tls=False,
    )
    service = EmailService(config)
    with pytest.raises(Exception) as exc_info:
        await service.send_verification_otp_email("someone@example.com", "Someone", "123456")
    assert "could not be delivered" in str(exc_info.value)
