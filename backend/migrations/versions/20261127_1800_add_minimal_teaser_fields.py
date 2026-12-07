"""add fields for the fixed launch teaser template

Revision ID: 20261127_1800
Revises: 20261127_1200
Create Date: 2026-11-27

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261127_1800"
down_revision: Union[str, Sequence[str], None] = "20261127_1200"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "generations",
        sa.Column("primary_color", sa.String(length=7), nullable=True),
    )
    op.add_column(
        "generations",
        sa.Column("secondary_color", sa.String(length=7), nullable=True),
    )
    op.add_column(
        "generations",
        sa.Column("launch_date", sa.Date(), nullable=True),
    )
    with op.batch_alter_table("generations") as batch_op:
        batch_op.alter_column(
            "prompt",
            existing_type=sa.Text(),
            nullable=True,
        )


def downgrade() -> None:
    with op.batch_alter_table("generations") as batch_op:
        batch_op.alter_column(
            "prompt",
            existing_type=sa.Text(),
            nullable=False,
        )
    op.drop_column("generations", "launch_date")
    op.drop_column("generations", "secondary_color")
    op.drop_column("generations", "primary_color")
