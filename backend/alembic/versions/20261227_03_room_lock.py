"""Add room lock state.

Revision ID: 20261227_03
Revises: 20261227_02
"""
from alembic import op
import sqlalchemy as sa


revision = "20261227_03"
down_revision = "20261227_02"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("watch_spaces")}
    if "is_locked" not in columns:
        op.add_column(
            "watch_spaces",
            sa.Column(
                "is_locked",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
            ),
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "is_locked" in {
        column["name"] for column in inspector.get_columns("watch_spaces")
    }:
        op.drop_column("watch_spaces", "is_locked")
