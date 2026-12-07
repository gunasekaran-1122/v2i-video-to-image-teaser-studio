"""add product name to generations

Revision ID: 20261120_0900
Revises: 20261119_1651
Create Date: 2026-11-20

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261120_0900"
down_revision: Union[str, Sequence[str], None] = "20261119_1651"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "generations",
        sa.Column("product_name", sa.String(length=100), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("generations", "product_name")
