"""What was said of a dish after cooking it.

Revision ID: e5a1c93b7d42
Revises: c41d7e2a9b10
Create Date: 2026-12-31 18:20:00.000000
"""

import sqlalchemy as sa
from alembic import op

revision: str = "e5a1c93b7d42"
down_revision: str | None = "c41d7e2a9b10"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "verdicts",
        sa.Column("group_id", sa.Uuid(), nullable=False),
        sa.Column("recipe_id", sa.String(length=64), nullable=False),
        sa.Column("liking", sa.String(length=8), nullable=True),
        sa.Column("remarks", sa.JSON(), nullable=False),
        sa.Column("passed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("said_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("group_id", name=op.f("pk_verdicts")),
    )


def downgrade() -> None:
    op.drop_table("verdicts")
