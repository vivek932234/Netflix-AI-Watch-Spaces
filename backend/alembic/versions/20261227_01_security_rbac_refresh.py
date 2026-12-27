"""Add RBAC fields and refresh token storage.

Revision ID: 20261227_01
Revises: None
"""
from alembic import op
import sqlalchemy as sa


revision = "20261227_01"
down_revision = "20261227_00"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    user_columns = {column["name"] for column in inspector.get_columns("users")}
    if "role" not in user_columns:
        op.add_column(
            "users",
            sa.Column("role", sa.String(length=20), nullable=False, server_default="viewer"),
        )
    if not any(index["name"] == "ix_users_role" for index in inspector.get_indexes("users")):
        op.create_index("ix_users_role", "users", ["role"], unique=False)
    if "subtitle_locale" not in user_columns:
        op.add_column(
            "users",
            sa.Column("subtitle_locale", sa.String(length=10), nullable=False, server_default="en"),
        )
    if "genre_affinity" not in user_columns:
        op.add_column(
            "users",
            sa.Column("genre_affinity", sa.String(length=500), nullable=True),
        )
    if "refresh_tokens" not in inspector.get_table_names():
        op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("replaced_by_hash", sa.String(length=64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
        )
        op.create_index("ix_refresh_tokens_id", "refresh_tokens", ["id"], unique=False)
        op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"], unique=False)
        op.create_index("ix_refresh_tokens_token_hash", "refresh_tokens", ["token_hash"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_refresh_tokens_token_hash", table_name="refresh_tokens")
    op.drop_index("ix_refresh_tokens_user_id", table_name="refresh_tokens")
    op.drop_index("ix_refresh_tokens_id", table_name="refresh_tokens")
    op.drop_table("refresh_tokens")
    op.drop_column("users", "genre_affinity")
    op.drop_column("users", "subtitle_locale")
    op.drop_index("ix_users_role", table_name="users")
    op.drop_column("users", "role")
