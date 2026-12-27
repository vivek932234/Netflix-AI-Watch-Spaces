"""Baseline existing application schema for fresh databases.

Revision ID: 20261227_00
Revises: None
"""
from alembic import op

revision = "20261227_00"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    from app.database.connection import Base
    from app.models import (
        User,
        Title,
        WatchSpace,
        WatchSpaceParticipant,
        ChatMessage,
        TimelineEvent,
        SubtitleTrack,
        RefreshToken,
        Interaction,
        NarrativeVariation,
        VariationOption,
        VariationVote,
        SessionAnalytics,
        AIQuestion,
    )

    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    pass
