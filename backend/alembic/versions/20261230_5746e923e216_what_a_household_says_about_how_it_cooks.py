"""What a household says about how it cooks.

Revision ID: 5746e923e216
Revises: 7e8b0a600654
Create Date: 2026-12-30 23:30:13.637928
"""

import sqlalchemy as sa
from alembic import op

revision: str = "5746e923e216"
down_revision: str | None = "7e8b0a600654"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "preferences",
        sa.Column("name", sa.String(length=32), nullable=False),
        sa.Column("value", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("name", name=op.f("pk_preferences")),
    )


def downgrade() -> None:
    op.drop_table("preferences")
