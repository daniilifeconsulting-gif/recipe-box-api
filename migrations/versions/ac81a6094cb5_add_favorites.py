"""add favorites

Revision ID: ac81a6094cb5
Revises: 9b6f31e2c840
Create Date: 2026-12-21 00:37:38.698212
"""

from alembic import op
import sqlalchemy as sa


revision = "ac81a6094cb5"
down_revision = "9b6f31e2c840"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "favorites",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("recipe_id", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["recipe_id"],
            ["recipes.id"],
            ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id",
            "recipe_id",
            name="uq_favorites_user_recipe"
        )
    )


def downgrade():
    op.drop_table("favorites")
