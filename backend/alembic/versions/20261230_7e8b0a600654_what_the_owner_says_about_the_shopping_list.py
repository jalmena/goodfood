"""What the owner says about the shopping list.

Revision ID: 7e8b0a600654
Revises: 01f74db8e140
Create Date: 2026-12-30 23:10:58.922120
"""

import sqlalchemy as sa
from alembic import op

revision: str = "7e8b0a600654"
down_revision: str | None = "01f74db8e140"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "shopping_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("food_id", sa.String(length=64), nullable=True),
        sa.Column("text", sa.String(length=80), nullable=True),
        sa.Column("amount", sa.Double(), nullable=True),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("bought_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_shopping_items")),
    )
    with op.batch_alter_table("shopping_items", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_shopping_items_food_id"), ["food_id"], unique=False)

    op.create_table(
        "shopping_refusals",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("food_id", sa.String(length=64), nullable=True),
        sa.Column("recipe_id", sa.String(length=64), nullable=True),
        sa.Column("refused_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lifted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_shopping_refusals")),
    )
    with op.batch_alter_table("shopping_refusals", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_shopping_refusals_food_id"), ["food_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_shopping_refusals_recipe_id"), ["recipe_id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("shopping_refusals", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_shopping_refusals_recipe_id"))
        batch_op.drop_index(batch_op.f("ix_shopping_refusals_food_id"))

    op.drop_table("shopping_refusals")
    with op.batch_alter_table("shopping_items", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_shopping_items_food_id"))

    op.drop_table("shopping_items")
