import asyncio
import logging
import math
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import UploadFile
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    ensure_utc,
    generate_otp,
    generate_secure_token,
    hash_otp,
    hash_password,
    hash_refresh_token,
    hash_token,
    otp_matches,
    verify_password,
)
from app.models.email_verification_otp import EmailVerificationOtp
from app.models.password_reset_token import PasswordResetToken
from app.models.password_reset_otp import PasswordResetOtp
from app.models.pending_registration import PendingRegistration
from app.models.pending_registration_otp import PendingRegistrationOtp
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.repositories.auth_repository import AuthRepository
from app.schemas.auth import LoginRequest, RegisterRequest
from app.services.email_service import EmailDeliveryError, EmailService
from app.services.storage_service import StorageService, StorageError
from app.utils.file_validation import process_profile_photo

logger = logging.getLogger(__name__)


class AuthenticationError(Exception):
    def __init__(
        self,
        message: str,
        status_code: int = 401,
        code: str = "authentication_error",
        retry_after: int | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.retry_after = retry_after


class AuthService:
    def __init__(self, db: AsyncSession, email_service: EmailService) -> None:
        self.db = db
        self.repository = AuthRepository(db)
        self.email_service = email_service

    # ------------------------------------------------------------------ register
    async def register(
        self,
        request: RegisterRequest,
        photo: UploadFile | None = None,
    ) -> PendingRegistration:
        """Stage a registration and email an OTP.

        No ``users`` row is created here. The account is only inserted once the
        emailed code is verified, so abandoned sign-ups never become accounts.
        """
        if not self.email_service.is_configured:
            raise AuthenticationError(
                "Email delivery is not configured. Please contact support.",
                503,
                "email_not_configured",
            )

        email = str(request.email).strip().lower()
        if await self.repository.get_user_by_email(email) is not None:
            raise AuthenticationError(
                "An account with this email address already exists.",
                409,
                "email_already_registered",
            )

        pending = await self.repository.get_pending_registration_by_email(email)
        pending_id = pending.id if pending is not None else uuid.uuid4()

        new_photo_key: str | None = None
        if photo is not None and photo.filename:
            new_photo_key = await self._store_profile_photo(pending_id, photo)

        previous_photo = pending.profile_photo if pending is not None else None
        try:
            if pending is None:
                pending = PendingRegistration(
                    id=pending_id,
                    email=email,
                    full_name=request.full_name.strip(),
                    hashed_password=hash_password(request.password),
                    profile_photo=new_photo_key,
                )
                await self.repository.add_pending_registration(pending)
            else:
                pending.full_name = request.full_name.strip()
                pending.hashed_password = hash_password(request.password)
                if new_photo_key is not None:
                    pending.profile_photo = new_photo_key
                pending.updated_at = datetime.now(timezone.utc)

            otp_code = await self._issue_pending_verification_otp(pending)
            await self.email_service.send_verification_otp_email(
                pending.email,
                pending.full_name,
                otp_code,
            )
            await self.db.commit()
        except EmailDeliveryError as exc:
            await self.db.rollback()
            self._delete_photo(new_photo_key)
            raise AuthenticationError(
                "Your verification email could not be sent. Please try again shortly.",
                502,
                "email_delivery_failed",
            ) from exc
        except IntegrityError as exc:
            await self.db.rollback()
            self._delete_photo(new_photo_key)
            if await self.repository.get_user_by_email(email) is not None:
                raise AuthenticationError(
                    "An account with this email address already exists.",
                    409,
                    "email_already_registered",
                ) from exc
            raise AuthenticationError(
                "A registration for this email address is already in progress. "
                "Please check your inbox or request a new code.",
                409,
                "registration_in_progress",
            ) from exc
        except Exception:
            await self.db.rollback()
            self._delete_photo(new_photo_key)
            raise

        if (
            new_photo_key is not None
            and previous_photo is not None
            and previous_photo != new_photo_key
        ):
            self._delete_photo(previous_photo)
        return pending

    # --------------------------------------------------------------------- login
    async def login(self, request: LoginRequest) -> tuple[User, str, str, datetime]:
        email = str(request.email).strip().lower()
        user = await self.repository.get_user_by_email(email)
        if user is None:
            # A correct password for a staged registration should guide the
            # person to the OTP step instead of looking like a bad login.
            pending = await self.repository.get_pending_registration_by_email(email)
            if pending is not None and verify_password(
                request.password, pending.hashed_password
            ):
                raise AuthenticationError(
                    "Please verify your email address before signing in. "
                    "Enter the 6-digit code we sent to your inbox.",
                    403,
                    "email_not_verified",
                )
            raise AuthenticationError(
                "Invalid email or password.",
                401,
                "invalid_credentials",
            )
        if not verify_password(request.password, user.hashed_password):
            raise AuthenticationError(
                "Invalid email or password.",
                401,
                "invalid_credentials",
            )
        if not user.is_active:
            raise AuthenticationError(
                "This account is inactive. Please contact support.",
                403,
                "account_inactive",
            )
        if not user.is_email_verified:
            raise AuthenticationError(
                "Please verify your email address before signing in. "
                "Enter the 6-digit code we sent to your inbox.",
                403,
                "email_not_verified",
            )

        access_token, access_expires = create_access_token(user.id)
        refresh_token, refresh_expires = create_refresh_token(user.id)
        await self._store_refresh_token(user.id, refresh_token, refresh_expires)
        user.last_login_at = datetime.now(timezone.utc)
        await self.db.commit()
        return user, access_token, refresh_token, access_expires

    # ------------------------------------------------------------------- refresh
    async def refresh(self, refresh_token: str) -> tuple[User, str, str, datetime]:
        try:
            payload = decode_token(refresh_token, "refresh")
            user_id = uuid.UUID(payload["sub"])
        except (jwt.InvalidTokenError, ValueError, KeyError) as exc:
            raise AuthenticationError(
                "Invalid or expired refresh token.",
                401,
                "invalid_refresh_token",
            ) from exc

        stored = await self.repository.get_refresh_token(refresh_token)
        if stored is None or stored.revoked or stored.user_id != user_id:
            raise AuthenticationError(
                "Invalid or expired refresh token.",
                401,
                "invalid_refresh_token",
            )

        expires_at = ensure_utc(stored.expires_at)
        if expires_at <= datetime.now(timezone.utc):
            raise AuthenticationError(
                "Invalid or expired refresh token.",
                401,
                "invalid_refresh_token",
            )

        user = await self.repository.get_user_by_id(user_id)
        if user is None or not user.is_active:
            raise AuthenticationError(
                "This account is inactive. Please contact support.",
                403,
                "account_inactive",
            )
        if not user.is_email_verified:
            raise AuthenticationError(
                "Please verify your email address before signing in.",
                403,
                "email_not_verified",
            )

        access_token, access_expires = create_access_token(user.id)
        new_refresh_token, refresh_expires = create_refresh_token(user.id)
        new_hash = hash_refresh_token(new_refresh_token)
        await self.repository.revoke_refresh_token(
            stored,
            replacement_hash=new_hash,
        )
        await self._store_refresh_token(user.id, new_refresh_token, refresh_expires)
        await self.db.commit()
        return user, access_token, new_refresh_token, access_expires

    # -------------------------------------------------------------------- logout
    async def logout(self, refresh_token: str) -> None:
        try:
            decode_token(refresh_token, "refresh")
        except jwt.InvalidTokenError:
            return

        stored = await self.repository.get_refresh_token(refresh_token)
        if stored is not None and not stored.revoked:
            await self.repository.revoke_refresh_token(stored)
            await self.db.commit()

    # ------------------------------------------------------------ email verification
    async def verify_email_otp(self, email: str, code: str) -> tuple[User, bool]:
        """Verify a one-time code. Returns (user, already_verified)."""
        normalized = email.strip().lower()
        user = await self.repository.get_user_by_email(normalized)
        if user is not None:
            return await self._verify_user_email_otp(user, code)
        return await self._verify_pending_email_otp(normalized, code)

    async def _verify_user_email_otp(
        self, user: User, code: str
    ) -> tuple[User, bool]:
        """Legacy path for accounts created before pending registrations."""
        if not user.is_active:
            raise AuthenticationError(
                "Invalid or expired verification code. Please request a new code.",
                400,
                "invalid_verification_code",
            )

        if user.is_email_verified:
            await self.db.refresh(user, attribute_names=["role"])
            return user, True

        now = datetime.now(timezone.utc)
        latest = await self.repository.get_latest_email_verification_otp(user.id)
        if latest is None:
            raise AuthenticationError(
                "No verification code is active for this account. "
                "Please request a new code.",
                400,
                "verification_code_missing",
            )
        if latest.used_at is not None:
            raise AuthenticationError(
                "This verification code has already been used or replaced. "
                "Please request a new code.",
                409,
                "verification_code_used",
            )
        if ensure_utc(latest.expires_at) <= now:
            raise AuthenticationError(
                "This verification code has expired. Please request a new code.",
                410,
                "verification_code_expired",
            )

        max_attempts = max(1, settings.email_verification_otp_max_attempts)
        if latest.attempts >= max_attempts:
            raise AuthenticationError(
                "Too many incorrect attempts. Please request a new verification code.",
                429,
                "verification_attempts_exceeded",
            )

        if not otp_matches(user.id, code, latest.code_hash):
            # A replaced or already-used code should not burn attempts on the
            # current code, and the user deserves a clearer explanation.
            known = await self.repository.find_email_verification_otp_by_hash(
                user.id, hash_otp(user.id, code)
            )
            if known is not None:
                if known.used_at is not None:
                    raise AuthenticationError(
                        "This verification code has already been used or replaced. "
                        "Please use the latest code or request a new one.",
                        409,
                        "verification_code_used",
                    )
                if ensure_utc(known.expires_at) <= now:
                    raise AuthenticationError(
                        "This verification code has expired. Please request a new code.",
                        410,
                        "verification_code_expired",
                    )
                raise AuthenticationError(
                    "This verification code has been replaced. "
                    "Please use the latest code or request a new one.",
                    409,
                    "verification_code_used",
                )

            latest.attempts += 1
            remaining = max_attempts - latest.attempts
            if remaining <= 0:
                await self.db.commit()
                raise AuthenticationError(
                    "Too many incorrect attempts. Please request a new verification code.",
                    429,
                    "verification_attempts_exceeded",
                )
            await self.db.commit()
            noun = "attempt" if remaining == 1 else "attempts"
            raise AuthenticationError(
                f"Incorrect verification code. {remaining} {noun} remaining.",
                400,
                "invalid_verification_code",
            )

        user.is_email_verified = True
        latest.used_at = now
        await self.repository.invalidate_email_verification_otps(user.id, now)
        await self.db.commit()
        await self.db.refresh(user, attribute_names=["role"])
        return user, False

    async def _verify_pending_email_otp(
        self, email: str, code: str
    ) -> tuple[User, bool]:
        """Verify a staged registration and only then create the account."""
        registration = await self.repository.get_pending_registration_by_email(email)
        if registration is None:
            raise AuthenticationError(
                "Invalid or expired verification code. Please request a new code.",
                400,
                "invalid_verification_code",
            )

        now = datetime.now(timezone.utc)
        latest = await self.repository.get_latest_pending_registration_otp(
            registration.id
        )
        if latest is None:
            raise AuthenticationError(
                "No verification code is active for this registration. "
                "Please request a new code.",
                400,
                "verification_code_missing",
            )
        if latest.used_at is not None:
            raise AuthenticationError(
                "This verification code has already been used or replaced. "
                "Please request a new code.",
                409,
                "verification_code_used",
            )
        if ensure_utc(latest.expires_at) <= now:
            raise AuthenticationError(
                "This verification code has expired. Please request a new code.",
                410,
                "verification_code_expired",
            )

        max_attempts = max(1, settings.email_verification_otp_max_attempts)
        if latest.attempts >= max_attempts:
            raise AuthenticationError(
                "Too many incorrect attempts. Please request a new verification code.",
                429,
                "verification_attempts_exceeded",
            )

        if not otp_matches(registration.id, code, latest.code_hash):
            # Keep the same replaced/used-code explanations as the legacy path.
            known = await self.repository.find_pending_registration_otp_by_hash(
                registration.id, hash_otp(registration.id, code)
            )
            if known is not None:
                if known.used_at is not None:
                    raise AuthenticationError(
                        "This verification code has already been used or replaced. "
                        "Please use the latest code or request a new one.",
                        409,
                        "verification_code_used",
                    )
                if ensure_utc(known.expires_at) <= now:
                    raise AuthenticationError(
                        "This verification code has expired. Please request a new code.",
                        410,
                        "verification_code_expired",
                    )
                raise AuthenticationError(
                    "This verification code has been replaced. "
                    "Please use the latest code or request a new one.",
                    409,
                    "verification_code_used",
                )

            latest.attempts += 1
            remaining = max_attempts - latest.attempts
            if remaining <= 0:
                await self.db.commit()
                raise AuthenticationError(
                    "Too many incorrect attempts. Please request a new verification code.",
                    429,
                    "verification_attempts_exceeded",
                )
            await self.db.commit()
            noun = "attempt" if remaining == 1 else "attempts"
            raise AuthenticationError(
                f"Incorrect verification code. {remaining} {noun} remaining.",
                400,
                "invalid_verification_code",
            )

        roles = await self.repository.ensure_roles()
        user = User(
            id=registration.id,
            role_id=roles["user"].id,
            email=registration.email,
            full_name=registration.full_name,
            hashed_password=registration.hashed_password,
            is_active=True,
            is_email_verified=True,
            profile_photo=registration.profile_photo,
        )
        latest.used_at = now
        try:
            await self.repository.add_user(user)
            await self.repository.delete_pending_registration(registration)
            await self.db.commit()
        except IntegrityError as exc:
            await self.db.rollback()
            existing = await self.repository.get_user_by_email(email)
            if existing is not None and existing.is_email_verified:
                await self.db.refresh(existing, attribute_names=["role"])
                return existing, True
            raise AuthenticationError(
                "This registration could not be completed. Please request a new code.",
                409,
                "registration_conflict",
            ) from exc

        await self.db.refresh(user, attribute_names=["role"])
        return user, False

    async def resend_verification_otp(self, email: str) -> bool:
        if not self.email_service.is_configured:
            raise AuthenticationError(
                "Email delivery is not configured. Please contact support.",
                503,
                "email_not_configured",
            )

        normalized = email.strip().lower()
        user = await self.repository.get_user_by_email(normalized)
        if user is not None:
            if user.is_email_verified:
                raise AuthenticationError(
                    "This email address is already verified. You can sign in.",
                    400,
                    "email_already_verified",
                )
            if not user.is_active:
                return False

            latest = await self.repository.get_latest_email_verification_otp(user.id)
            await self._enforce_verification_resend_cooldown(
                latest.created_at if latest is not None else None
            )
            try:
                otp_code = await self._issue_verification_otp(user)
                await self.email_service.send_verification_otp_email(
                    user.email,
                    user.full_name,
                    otp_code,
                )
                await self.db.commit()
            except EmailDeliveryError as exc:
                await self.db.rollback()
                raise AuthenticationError(
                    "The verification email could not be sent. Please try again shortly.",
                    502,
                    "email_delivery_failed",
                ) from exc
            return True

        registration = await self.repository.get_pending_registration_by_email(
            normalized
        )
        if registration is None:
            return False

        latest = await self.repository.get_latest_pending_registration_otp(
            registration.id
        )
        await self._enforce_verification_resend_cooldown(
            latest.created_at if latest is not None else None
        )
        try:
            otp_code = await self._issue_pending_verification_otp(registration)
            await self.email_service.send_verification_otp_email(
                registration.email,
                registration.full_name,
                otp_code,
            )
            await self.db.commit()
        except EmailDeliveryError as exc:
            await self.db.rollback()
            raise AuthenticationError(
                "The verification email could not be sent. Please try again shortly.",
                502,
                "email_delivery_failed",
            ) from exc
        return True

    async def _enforce_verification_resend_cooldown(
        self, last_sent_at: datetime | None
    ) -> None:
        if last_sent_at is None:
            return
        cooldown = max(0, settings.email_verification_resend_cooldown_seconds)
        if not cooldown:
            return
        now = datetime.now(timezone.utc)
        elapsed = (now - ensure_utc(last_sent_at)).total_seconds()
        if elapsed < cooldown:
            retry_after = max(1, math.ceil(cooldown - elapsed))
            raise AuthenticationError(
                f"Please wait {retry_after} seconds before requesting another code.",
                429,
                "resend_cooldown",
                retry_after,
            )

    # ------------------------------------------------------------- password reset
    async def request_password_reset(self, email: str) -> None:
        """Always behave generically to avoid disclosing account existence."""
        if not self.email_service.is_configured:
            raise AuthenticationError(
                "Email delivery is not configured. Please contact support.",
                503,
                "email_not_configured",
            )

        user = await self.repository.get_user_by_email(email.strip().lower())
        if user is None or not user.is_active:
            return

        now = datetime.now(timezone.utc)
        cooldown = max(0, settings.password_reset_resend_cooldown_seconds)
        latest = await self.repository.get_latest_password_reset_token(user.id)
        if latest is not None and cooldown:
            elapsed = (now - ensure_utc(latest.created_at)).total_seconds()
            if elapsed < cooldown:
                return

        try:
            raw_token = await self._issue_password_reset_token(user)
            await self.email_service.send_password_reset_email(
                user.email,
                user.full_name,
                raw_token,
            )
            await self.db.commit()
        except EmailDeliveryError:
            await self.db.rollback()
            # Never log the reset token or hash. The caller still receives the
            # generic response, so account existence is not disclosed.
            logger.exception("Password reset email delivery failed")

    async def request_password_reset_otp(self, email: str) -> None:
        """Send a 6-digit OTP to the user's email for password reset."""
        if not self.email_service.is_configured:
            raise AuthenticationError(
                "Email delivery is not configured. Please contact support.",
                503,
                "email_not_configured",
            )

        user = await self.repository.get_user_by_email(email.strip().lower())
        if user is None or not user.is_active:
            return

        now = datetime.now(timezone.utc)
        cooldown = max(0, settings.password_reset_resend_cooldown_seconds)
        latest = await self.repository.get_latest_password_reset_otp(user.id)
        if latest is not None and cooldown:
            elapsed = (now - ensure_utc(latest.created_at)).total_seconds()
            if elapsed < cooldown:
                return

        try:
            otp_code = await self._issue_password_reset_otp(user)
            await self.email_service.send_password_reset_otp_email(
                user.email,
                user.full_name,
                otp_code,
            )
            await self.db.commit()
        except EmailDeliveryError:
            await self.db.rollback()
            logger.exception("Password reset OTP email delivery failed")

    async def verify_password_reset_otp(self, email: str, code: str) -> bool:
        """Verify a 6-digit OTP for password reset. Returns True if successful."""
        user = await self.repository.get_user_by_email(email.strip().lower())
        if user is None or not user.is_active:
            return False

        now = datetime.now(timezone.utc)
        latest = await self.repository.get_latest_password_reset_otp(user.id)
        if latest is None:
            return False

        if latest.used_at is not None:
            return False
        if ensure_utc(latest.expires_at) <= now:
            return False

        max_attempts = max(1, settings.email_verification_otp_max_attempts)
        if latest.attempts >= max_attempts:
            return False

        if not otp_matches(user.id, code, latest.code_hash):
            latest.attempts += 1
            await self.db.commit()
            return False

        # Do not consume the OTP here. The reset step validates it again and
        # only marks it used once the password has actually been changed.
        return True

    async def reset_password(self, raw_token: str, new_password: str) -> User:
        token = await self.repository.get_password_reset_token_by_hash(
            hash_token(raw_token)
        )
        if token is None:
            raise AuthenticationError(
                "This password reset link is invalid. Please request a new one.",
                400,
                "invalid_reset_token",
            )

        now = datetime.now(timezone.utc)
        if token.used_at is not None:
            raise AuthenticationError(
                "This password reset link has already been used.",
                409,
                "reset_token_used",
            )
        if ensure_utc(token.expires_at) <= now:
            raise AuthenticationError(
                "This password reset link has expired. Please request a new one.",
                410,
                "reset_token_expired",
            )

        user = await self.repository.get_user_by_id(token.user_id)
        if user is None or not user.is_active:
            raise AuthenticationError(
                "This password reset link is invalid. Please request a new one.",
                400,
                "invalid_reset_token",
            )

        user.hashed_password = hash_password(new_password)
        token.used_at = now
        await self.repository.invalidate_password_reset_tokens(user.id, now)
        # A password change signs the account out everywhere.
        await self.repository.revoke_all_for_user(user.id)
        await self.db.commit()
        await self.db.refresh(user, attribute_names=["role"])
        return user

    async def reset_password_by_otp(
        self, email: str, code: str, new_password: str
    ) -> User:
        """Reset a user's password after validating their password-reset OTP.

        Verification does not consume the OTP, so this method checks the code
        again and marks it used only once the password has actually changed.
        """
        if not self.email_service.is_configured:
            raise AuthenticationError(
                "Email delivery is not configured. Please contact support.",
                503,
                "email_not_configured",
            )

        user = await self.repository.get_user_by_email(email.strip().lower())
        if user is None or not user.is_active:
            raise AuthenticationError(
                "User account not found or inactive.",
                404,
                "user_not_found",
            )

        if not await self.verify_password_reset_otp(email, code):
            raise AuthenticationError(
                "Invalid or expired verification code. Please request a new code.",
                400,
                "invalid_verification_code",
            )

        now = datetime.now(timezone.utc)
        latest = await self.repository.get_latest_password_reset_otp(user.id)
        if latest is None or latest.used_at is not None:
            raise AuthenticationError(
                "Invalid or expired verification code. Please request a new code.",
                400,
                "invalid_verification_code",
            )

        user.hashed_password = hash_password(new_password)
        latest.used_at = now
        await self.repository.invalidate_password_reset_otps(user.id, now)
        # A password change signs the account out everywhere.
        await self.repository.revoke_all_for_user(user.id)
        await self.db.commit()
        await self.db.refresh(user, attribute_names=["role"])
        return user

    # ------------------------------------------------------------------- helpers
    async def _issue_verification_otp(self, user: User) -> str:
        now = datetime.now(timezone.utc)
        await self.repository.invalidate_email_verification_otps(user.id, now)
        code = generate_otp()
        await self.repository.add_email_verification_otp(
            EmailVerificationOtp(
                user_id=user.id,
                code_hash=hash_otp(user.id, code),
                expires_at=now
                + timedelta(
                    minutes=max(1, settings.email_verification_otp_expire_minutes)
                ),
                attempts=0,
            )
        )
        return code

    async def _issue_pending_verification_otp(
        self, registration: PendingRegistration
    ) -> str:
        now = datetime.now(timezone.utc)
        await self.repository.invalidate_pending_registration_otps(
            registration.id, now
        )
        code = generate_otp()
        await self.repository.add_pending_registration_otp(
            PendingRegistrationOtp(
                pending_registration_id=registration.id,
                code_hash=hash_otp(registration.id, code),
                expires_at=now
                + timedelta(
                    minutes=max(1, settings.email_verification_otp_expire_minutes)
                ),
                attempts=0,
            )
        )
        registration.updated_at = now
        return code

    async def _issue_password_reset_token(self, user: User) -> str:
        now = datetime.now(timezone.utc)
        await self.repository.invalidate_password_reset_tokens(user.id, now)
        raw_token = generate_secure_token()
        await self.repository.add_password_reset_token(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_token(raw_token),
                expires_at=now
                + timedelta(minutes=max(1, settings.password_reset_expire_minutes)),
            )
        )
        return raw_token

    async def _issue_password_reset_otp(self, user: User) -> str:
        now = datetime.now(timezone.utc)
        await self.repository.invalidate_password_reset_otps(user.id, now)
        code = generate_otp()
        await self.repository.add_password_reset_otp(
            PasswordResetOtp(
                user_id=user.id,
                code_hash=hash_otp(user.id, code),
                expires_at=now
                + timedelta(
                    minutes=max(1, settings.email_verification_otp_expire_minutes)
                ),
                attempts=0,
            )
        )
        return code

    async def _store_refresh_token(
        self,
        user_id: uuid.UUID,
        token: str,
        expires_at: datetime,
    ) -> None:
        await self.repository.add_refresh_token(
            RefreshToken(
                user_id=user_id,
                token_hash=hash_refresh_token(token),
                expires_at=expires_at,
                revoked=False,
            )
        )

    async def _store_profile_photo(
        self,
        user_id: uuid.UUID,
        photo: UploadFile,
    ) -> str:
        max_bytes = max(1, settings.max_profile_photo_size_mb) * 1024 * 1024
        data = await photo.read(max_bytes + 1)
        if len(data) > max_bytes:
            raise AuthenticationError(
                f"Profile photo must be smaller than {settings.max_profile_photo_size_mb} MB.",
                413,
                "profile_photo_too_large",
            )
        try:
            processed, suffix, _ = await asyncio.to_thread(
                process_profile_photo,
                photo,
                data,
                settings.max_profile_photo_size_mb,
            )
        except ValueError as exc:
            raise AuthenticationError(str(exc), 422, "invalid_profile_photo") from exc

        storage = StorageService()
        try:
            return await asyncio.to_thread(
                storage.save_generated,
                user_id,
                "avatars",
                suffix,
                processed,
            )
        except StorageError as exc:
            raise AuthenticationError(
                "The profile photo could not be stored. Please try again.",
                500,
                "profile_photo_storage_failed",
            ) from exc

    @staticmethod
    def _delete_photo(photo_key: str | None) -> None:
        if not photo_key:
            return
        try:
            StorageService().delete(photo_key)
        except (OSError, StorageError):
            logger.warning("Could not remove unused profile photo during rollback")
