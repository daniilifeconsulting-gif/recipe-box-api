"""Enforce recipe ownership and valid user roles

Revision ID: 44e4ab42a663
Revises: 1ce194b24256
Create Date: 2026-12-05 06:38:57.456537

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '44e4ab42a663'
down_revision = '1ce194b24256'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("users") as batch_op:
        batch_op.create_check_constraint(
            "ck_users_valid_role",
            "role IN ('user', 'admin')"
        )

    with op.batch_alter_table("recipes") as batch_op:
        batch_op.alter_column(
            "owner_id",
            existing_type=sa.Integer(),
            nullable=False
        )


def downgrade():
    with op.batch_alter_table("recipes") as batch_op:
        batch_op.alter_column(
            "owner_id",
            existing_type=sa.Integer(),
            nullable=True
        )

    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_constraint(
            "ck_users_valid_role",
            type_="check"
        )
