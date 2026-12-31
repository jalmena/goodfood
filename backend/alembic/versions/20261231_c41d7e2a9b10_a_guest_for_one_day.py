"""A guest for one day.

Revision ID: c41d7e2a9b10
Revises: a2820a79bafa
Create Date: 2026-12-31 12:40:00.000000
"""

import sqlalchemy as sa
from alembic import op

revision: str = "c41d7e2a9b10"
down_revision: str | None = "a2820a79bafa"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("diners", schema=None) as batch_op:
        batch_op.add_column(sa.Column("only_on", sa.Date(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("diners", schema=None) as batch_op:
        batch_op.drop_column("only_on")
