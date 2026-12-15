"""add password reset otp user index

Revision ID: 20261214_1200
Revises: 20261207_1200
Create Date: 2026-12-14 12:00:00

"""
from typing import Sequence, Union

from alembic import op

revision: str = "20261214_1200"
down_revision: Union[str, Sequence[str], None] = "20261207_1200"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        "ix_password_reset_otps_user_id",
        "password_reset_otps",
        ["user_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_password_reset_otps_user_id",
        table_name="password_reset_otps",
    )
