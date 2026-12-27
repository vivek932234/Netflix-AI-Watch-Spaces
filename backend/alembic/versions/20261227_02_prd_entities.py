"""Add interactions, variations, AI activity and session analytics.

Revision ID: 20261227_02
Revises: 20261227_01
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20261227_02"
down_revision = "20261227_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    table_names = set(inspector.get_table_names())
    if "interactions" not in table_names:
        op.create_table(
        "interactions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("title_id", sa.Integer(), nullable=False),
        sa.Column("watched_seconds", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("rating", sa.SmallInteger(), nullable=True),
        sa.Column("co_watch_user_ids", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["title_id"], ["titles.id"], ondelete="CASCADE"),
    )
        op.create_index("ix_interactions_id", "interactions", ["id"])
        op.create_index("ix_interactions_user_id", "interactions", ["user_id"])
        op.create_index("ix_interactions_title_id", "interactions", ["title_id"])

    if "narrative_variations" not in table_names:
        op.create_table(
        "narrative_variations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title_id", sa.Integer(), nullable=False),
        sa.Column("ts_seconds", sa.Integer(), nullable=False),
        sa.Column("label", sa.String(255), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="closed"),
        sa.Column("closes_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("winning_option_id", sa.Integer(), nullable=True),
        sa.Column("metadata_payload", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["title_id"], ["titles.id"], ondelete="CASCADE"),
    )
        op.create_index("ix_narrative_variations_id", "narrative_variations", ["id"])
        op.create_index("ix_narrative_variations_title_timestamp", "narrative_variations", ["title_id", "ts_seconds"])

    if "variation_options" not in table_names:
        op.create_table(
        "variation_options",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("variation_id", sa.Integer(), nullable=False),
        sa.Column("label", sa.String(255), nullable=False),
        sa.Column("asset_ref", sa.String(500), nullable=True),
        sa.Column("payload", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.ForeignKeyConstraint(["variation_id"], ["narrative_variations.id"], ondelete="CASCADE"),
    )
        op.create_index("ix_variation_options_id", "variation_options", ["id"])

    if "variation_votes" not in table_names:
        op.create_table(
        "variation_votes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("variation_id", sa.Integer(), nullable=False),
        sa.Column("option_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["variation_id"], ["narrative_variations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["option_id"], ["variation_options.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("variation_id", "user_id", name="uq_variation_vote_user"),
    )
        op.create_index("ix_variation_votes_id", "variation_votes", ["id"])

    if "session_analytics" not in table_names:
        op.create_table(
        "session_analytics",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("watch_space_id", sa.Integer(), nullable=False),
        sa.Column("duration_seconds", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("peak_concurrent_participants", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("ai_questions_asked", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("trivia_cards_surfaced", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("chat_activity_volume", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["watch_space_id"], ["watch_spaces.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("watch_space_id"),
    )
        op.create_index("ix_session_analytics_id", "session_analytics", ["id"])

    if "ai_questions" not in table_names:
        op.create_table(
        "ai_questions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("watch_space_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("current_ts_seconds", sa.Integer(), nullable=False),
        sa.Column("question", sa.String(500), nullable=False),
        sa.Column("answer", sa.String(5000), nullable=False),
        sa.Column("source_event_ids", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["watch_space_id"], ["watch_spaces.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
    )
        op.create_index("ix_ai_questions_id", "ai_questions", ["id"])
        op.create_index("ix_ai_questions_watch_space_id", "ai_questions", ["watch_space_id"])


def downgrade() -> None:
    op.drop_table("ai_questions")
    op.drop_table("session_analytics")
    op.drop_table("variation_votes")
    op.drop_table("variation_options")
    op.drop_table("narrative_variations")
    op.drop_table("interactions")
