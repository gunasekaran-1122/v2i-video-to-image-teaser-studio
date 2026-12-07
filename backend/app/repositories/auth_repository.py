import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import hash_refresh_token
from app.models.email_verification_otp import EmailVerificationOtp
from app.models.password_reset_token import PasswordResetToken
from app.models.password_reset_otp import PasswordResetOtp
from app.models.pending_registration import PendingRegistration
from app.models.pending_registration_otp import PendingRegistrationOtp
from app.models.refresh_token import RefreshToken
from app.models.role import Role
from app.models.user import User


class AuthRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def ensure_roles(self) -> dict[str, Role]:
        result = await self.db.execute(select(Role))
        roles = {role.name: role for role in result.scalars().all()}
        for name in ("user", "admin"):
            if name not in roles:
                role = Role(name=name)
                self.db.add(role)
                roles[name] = role
        await self.db.flush()
        return roles

    async def get_user_by_email(self, email: str) -> User | None:
        result = await self.db.execute(
            select(User).where(User.email == email).options(selectinload(User.role))
        )
        return result.scalar_one_or_none()

    async def get_user_by_id(self, user_id: uuid.UUID) -> User | None:
        result = await self.db.execute(
            select(User).where(User.id == user_id).options(selectinload(User.role))
        )
        return result.scalar_one_or_none()

    async def add_user(self, user: User) -> User:
        self.db.add(user)
        await self.db.flush()
        await self.db.refresh(user)
        return user

    async def add_pending_registration(
        self, registration: PendingRegistration
    ) -> PendingRegistration:
        self.db.add(registration)
        await self.db.flush()
        return registration

    async def get_pending_registration_by_email(
        self, email: str
    ) -> PendingRegistration | None:
        result = await self.db.execute(
            select(PendingRegistration).where(PendingRegistration.email == email)
        )
        return result.scalar_one_or_none()

    async def delete_pending_registration(
        self, registration: PendingRegistration
    ) -> None:
        await self.db.delete(registration)
        await self.db.flush()

    async def add_pending_registration_otp(
        self, otp: PendingRegistrationOtp
    ) -> PendingRegistrationOtp:
        self.db.add(otp)
        await self.db.flush()
        return otp

    async def get_latest_pending_registration_otp(
        self, registration_id: uuid.UUID
    ) -> PendingRegistrationOtp | None:
        result = await self.db.execute(
            select(PendingRegistrationOtp)
            .where(
                PendingRegistrationOtp.pending_registration_id == registration_id
            )
            .order_by(PendingRegistrationOtp.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def find_pending_registration_otp_by_hash(
        self, registration_id: uuid.UUID, code_hash: str
    ) -> PendingRegistrationOtp | None:
        result = await self.db.execute(
            select(PendingRegistrationOtp)
            .where(
                PendingRegistrationOtp.pending_registration_id == registration_id,
                PendingRegistrationOtp.code_hash == code_hash,
            )
            .order_by(PendingRegistrationOtp.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def invalidate_pending_registration_otps(
        self, registration_id: uuid.UUID, used_at: datetime
    ) -> None:
        result = await self.db.execute(
            select(PendingRegistrationOtp).where(
                PendingRegistrationOtp.pending_registration_id == registration_id,
                PendingRegistrationOtp.used_at.is_(None),
            )
        )
        for otp in result.scalars().all():
            otp.used_at = used_at
        await self.db.flush()

    async def add_refresh_token(self, refresh_token: RefreshToken) -> RefreshToken:
        self.db.add(refresh_token)
        await self.db.flush()
        return refresh_token

    async def get_refresh_token(self, token: str) -> RefreshToken | None:
        result = await self.db.execute(
            select(RefreshToken).where(
                RefreshToken.token_hash == hash_refresh_token(token)
            )
        )
        return result.scalar_one_or_none()

    async def revoke_refresh_token(
        self,
        stored_token: RefreshToken,
        replacement_hash: str | None = None,
    ) -> None:
        stored_token.revoked = True
        stored_token.replaced_by_token_hash = replacement_hash
        await self.db.flush()

    async def revoke_all_for_user(self, user_id: uuid.UUID) -> None:
        result = await self.db.execute(
            select(RefreshToken).where(
                RefreshToken.user_id == user_id,
                RefreshToken.revoked.is_(False),
            )
        )
        for stored_token in result.scalars().all():
            stored_token.revoked = True
        await self.db.flush()

    async def add_email_verification_otp(
        self, otp: EmailVerificationOtp
    ) -> EmailVerificationOtp:
        self.db.add(otp)
        await self.db.flush()
        return otp

    async def get_latest_email_verification_otp(
        self, user_id: uuid.UUID
    ) -> EmailVerificationOtp | None:
        result = await self.db.execute(
            select(EmailVerificationOtp)
            .where(EmailVerificationOtp.user_id == user_id)
            .order_by(EmailVerificationOtp.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def find_email_verification_otp_by_hash(
        self, user_id: uuid.UUID, code_hash: str
    ) -> EmailVerificationOtp | None:
        result = await self.db.execute(
            select(EmailVerificationOtp)
            .where(
                EmailVerificationOtp.user_id == user_id,
                EmailVerificationOtp.code_hash == code_hash,
            )
            .order_by(EmailVerificationOtp.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def invalidate_email_verification_otps(
        self, user_id: uuid.UUID, used_at: datetime
    ) -> None:
        result = await self.db.execute(
            select(EmailVerificationOtp).where(
                EmailVerificationOtp.user_id == user_id,
                EmailVerificationOtp.used_at.is_(None),
            )
        )
        for otp in result.scalars().all():
            otp.used_at = used_at
        await self.db.flush()

    async def add_password_reset_token(
        self, token: PasswordResetToken
    ) -> PasswordResetToken:
        self.db.add(token)
        await self.db.flush()
        return token

    async def get_password_reset_token_by_hash(
        self, token_hash: str
    ) -> PasswordResetToken | None:
        result = await self.db.execute(
            select(PasswordResetToken).where(
                PasswordResetToken.token_hash == token_hash
            )
        )
        return result.scalar_one_or_none()

    async def get_latest_password_reset_token(
        self, user_id: uuid.UUID
    ) -> PasswordResetToken | None:
        result = await self.db.execute(
            select(PasswordResetToken)
            .where(PasswordResetToken.user_id == user_id)
            .order_by(PasswordResetToken.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def invalidate_password_reset_tokens(
        self, user_id: uuid.UUID, used_at: datetime
    ) -> None:
        result = await self.db.execute(
            select(PasswordResetToken).where(
                PasswordResetToken.user_id == user_id,
                PasswordResetToken.used_at.is_(None),
            )
        )
        for token in result.scalars().all():
            token.used_at = used_at
        await self.db.flush()

    async def get_latest_password_reset_otp(
        self, user_id: uuid.UUID
    ) -> PasswordResetOtp | None:
        result = await self.db.execute(
            select(PasswordResetOtp).where(
                PasswordResetOtp.user_id == user_id
            )
            .order_by(PasswordResetOtp.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def invalidate_password_reset_otps(
        self, user_id: uuid.UUID, used_at: datetime
    ) -> None:
        result = await self.db.execute(
            select(PasswordResetOtp).where(
                PasswordResetOtp.user_id == user_id,
                PasswordResetOtp.used_at.is_(None),
            )
        )
        for otp in result.scalars().all():
            otp.used_at = used_at
        await self.db.flush()

    async def add_password_reset_otp(
        self, otp: PasswordResetOtp
    ) -> PasswordResetOtp:
        self.db.add(otp)
        await self.db.flush()
        return otp
