"""The diners.

Revision ID: 3057ce20e191
Revises: 5746e923e216
Create Date: 2026-12-31 00:03:08.615200
"""

import sqlalchemy as sa
from alembic import op

revision: str = "3057ce20e191"
down_revision: str | None = "5746e923e216"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "diners",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=40), nullable=False),
        sa.Column("kind", sa.String(length=8), nullable=False),
        sa.Column("diet", sa.String(length=16), nullable=False),
        sa.Column("appetite", sa.Double(), nullable=False),
        sa.Column("goal", sa.String(length=16), nullable=False),
        sa.Column("allergies", sa.JSON(), nullable=False),
        sa.Column("dislikes", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_diners")),
    )


def downgrade() -> None:
    op.drop_table("diners")
