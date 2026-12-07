"""add pending registrations

Revision ID: 20261207_1200
Revises: 20261207_1000
Create Date: 2026-12-07 12:00:00.000000

Registrations are held in ``pending_registrations`` until the emailed OTP is
verified. Only then is the ``users`` row created, so abandoned or unverified
sign-ups never become accounts.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20261207_1200"
down_revision: Union[str, Sequence[str], None] = "20261207_1000"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "pending_registrations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("full_name", sa.String(length=200), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("profile_photo", sa.String(length=500), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_pending_registrations_email"),
        "pending_registrations",
        ["email"],
        unique=True,
    )

    op.create_table(
        "pending_registration_otps",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "pending_registration_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column("code_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "attempts",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["pending_registration_id"],
            ["pending_registrations.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_pending_registration_otps_pending_registration_id"),
        "pending_registration_otps",
        ["pending_registration_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_pending_registration_otps_code_hash"),
        "pending_registration_otps",
        ["code_hash"],
        unique=False,
    )
    op.create_index(
        op.f("ix_pending_registration_otps_expires_at"),
        "pending_registration_otps",
        ["expires_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_pending_registration_otps_expires_at"),
        table_name="pending_registration_otps",
    )
    op.drop_index(
        op.f("ix_pending_registration_otps_code_hash"),
        table_name="pending_registration_otps",
    )
    op.drop_index(
        op.f("ix_pending_registration_otps_pending_registration_id"),
        table_name="pending_registration_otps",
    )
    op.drop_table("pending_registration_otps")
    op.drop_index(
        op.f("ix_pending_registrations_email"),
        table_name="pending_registrations",
    )
    op.drop_table("pending_registrations")
