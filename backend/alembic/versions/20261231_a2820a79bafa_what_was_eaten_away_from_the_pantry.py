"""What was eaten away from the pantry.

Revision ID: a2820a79bafa
Revises: 3057ce20e191
Create Date: 2026-12-31 00:30:23.368928
"""

import sqlalchemy as sa
from alembic import op

revision: str = "a2820a79bafa"
down_revision: str | None = "3057ce20e191"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "eaten",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("plate", sa.String(length=64), nullable=True),
        sa.Column("recipe", sa.String(length=64), nullable=True),
        sa.Column("vegetarian", sa.Boolean(), nullable=False),
        sa.Column("text", sa.String(length=80), nullable=True),
        sa.Column("servings", sa.Double(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_eaten")),
    )
    with op.batch_alter_table("eaten", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_eaten_at"), ["at"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("eaten", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_eaten_at"))

    op.drop_table("eaten")
