"""Track the actual start time of a Watch Space.

Revision ID: 20261227_04
Revises: 20261227_03
"""
from alembic import op
import sqlalchemy as sa


revision = "20261227_04"
down_revision = "20261227_03"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {
        column["name"]
        for column in sa.inspect(op.get_bind()).get_columns("watch_spaces")
    }
    if "started_at" not in columns:
        op.add_column(
            "watch_spaces",
            sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        )


def downgrade() -> None:
    columns = {
        column["name"]
        for column in sa.inspect(op.get_bind()).get_columns("watch_spaces")
    }
    if "started_at" in columns:
        op.drop_column("watch_spaces", "started_at")
