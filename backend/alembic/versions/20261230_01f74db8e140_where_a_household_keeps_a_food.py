"""Where a household keeps a food.

Revision ID: 01f74db8e140
Revises: 99f0e26fbf85
Create Date: 2026-12-30 21:43:41.958692
"""

import sqlalchemy as sa
from alembic import op

revision: str = "01f74db8e140"
down_revision: str | None = "99f0e26fbf85"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "kept_places",
        sa.Column("food_id", sa.String(length=64), nullable=False),
        sa.Column("place", sa.String(length=16), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("food_id", name=op.f("pk_kept_places")),
    )


def downgrade() -> None:
    op.drop_table("kept_places")
