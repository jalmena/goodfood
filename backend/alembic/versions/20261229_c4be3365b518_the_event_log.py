"""The event log.

Revision ID: c4be3365b518
Revises:
Create Date: 2026-12-29 15:00:03.140350
"""

import sqlalchemy as sa
from alembic import op

revision: str = "c4be3365b518"
down_revision: str | None = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("group_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(length=16), nullable=False),
        sa.Column("food_id", sa.String(length=64), nullable=True),
        sa.Column("amount", sa.Double(), nullable=True),
        sa.Column("level", sa.String(length=8), nullable=True),
        sa.Column("place", sa.String(length=16), nullable=True),
        sa.Column("recipe_id", sa.String(length=64), nullable=True),
        sa.Column("portions", sa.Double(), nullable=True),
        sa.Column("undoes", sa.Uuid(), nullable=True),
        sa.Column("detail", sa.JSON(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_events")),
    )
    with op.batch_alter_table("events", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_events_at"), ["at"], unique=False)
        batch_op.create_index(batch_op.f("ix_events_food_id"), ["food_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_events_group_id"), ["group_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_events_undoes"), ["undoes"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("events", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_events_undoes"))
        batch_op.drop_index(batch_op.f("ix_events_group_id"))
        batch_op.drop_index(batch_op.f("ix_events_food_id"))
        batch_op.drop_index(batch_op.f("ix_events_at"))
    op.drop_table("events")
