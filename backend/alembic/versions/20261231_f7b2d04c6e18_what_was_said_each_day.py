"""What goodfood decided to say on each day.

Revision ID: f7b2d04c6e18
Revises: e5a1c93b7d42
Create Date: 2026-12-31 20:10:00.000000
"""

import sqlalchemy as sa
from alembic import op

revision: str = "f7b2d04c6e18"
down_revision: str | None = "e5a1c93b7d42"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "notices",
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("message", sa.String(length=400), nullable=False),
        sa.Column("path", sa.String(length=160), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("day", name=op.f("pk_notices")),
    )


def downgrade() -> None:
    op.drop_table("notices")
