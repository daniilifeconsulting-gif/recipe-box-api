"""Rename recipe owner_id to user_id."""

from alembic import op

revision = "9b6f31e2c840"
down_revision = "44e4ab42a663"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        "ALTER TABLE recipes RENAME COLUMN owner_id TO user_id"
    )


def downgrade():
    op.execute(
        "ALTER TABLE recipes RENAME COLUMN user_id TO owner_id"
    )
