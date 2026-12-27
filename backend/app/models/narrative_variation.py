from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

from app.database.connection import Base


class NarrativeVariation(Base):
    __tablename__ = "narrative_variations"

    id = Column(Integer, primary_key=True, index=True)
    title_id = Column(Integer, ForeignKey("titles.id", ondelete="CASCADE"), nullable=False)
    ts_seconds = Column(Integer, nullable=False)
    label = Column(String(255), nullable=False)
    status = Column(String(20), nullable=False, default="closed")
    closes_at = Column(DateTime(timezone=True), nullable=True)
    winning_option_id = Column(Integer, nullable=True)
    metadata_payload = Column(JSONB, nullable=False, default=dict)
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    __table_args__ = (
        Index(
            "ix_narrative_variations_title_timestamp",
            "title_id",
            "ts_seconds",
        ),
    )


class VariationOption(Base):
    __tablename__ = "variation_options"

    id = Column(Integer, primary_key=True, index=True)
    variation_id = Column(
        Integer,
        ForeignKey("narrative_variations.id", ondelete="CASCADE"),
        nullable=False,
    )
    label = Column(String(255), nullable=False)
    asset_ref = Column(String(500), nullable=True)
    payload = Column(JSONB, nullable=False, default=dict)


class VariationVote(Base):
    __tablename__ = "variation_votes"

    id = Column(Integer, primary_key=True, index=True)
    variation_id = Column(
        Integer,
        ForeignKey("narrative_variations.id", ondelete="CASCADE"),
        nullable=False,
    )
    option_id = Column(
        Integer,
        ForeignKey("variation_options.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    __table_args__ = (
        UniqueConstraint(
            "variation_id",
            "user_id",
            name="uq_variation_vote_user",
        ),
    )
