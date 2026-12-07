"""add poster generation fields

Revision ID: 20261127_1200
Revises: 20261120_0900
Create Date: 2026-11-27

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261127_1200"
down_revision: Union[str, Sequence[str], None] = "20261120_0900"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "generations",
        sa.Column(
            "generation_type",
            sa.String(length=20),
            server_default="teaser",
            nullable=False,
        ),
    )
    op.add_column(
        "generations",
        sa.Column("price_inr", sa.Numeric(precision=12, scale=2), nullable=True),
    )
    op.add_column(
        "generations",
        sa.Column("contact_email", sa.String(length=120), nullable=True),
    )
    op.add_column(
        "generations",
        sa.Column("mobile_number", sa.String(length=24), nullable=True),
    )
    op.add_column(
        "generations",
        sa.Column("aspect_ratio", sa.String(length=5), nullable=True),
    )
    op.create_index(
        "ix_generations_generation_type",
        "generations",
        ["generation_type"],
    )


def downgrade() -> None:
    op.drop_index("ix_generations_generation_type", table_name="generations")
    op.drop_column("generations", "aspect_ratio")
    op.drop_column("generations", "mobile_number")
    op.drop_column("generations", "contact_email")
    op.drop_column("generations", "price_inr")
    op.drop_column("generations", "generation_type")
