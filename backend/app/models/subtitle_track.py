
from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    ForeignKey,
    DateTime,
    UniqueConstraint,
    Index,
    func
)

from app.database.connection import Base


class SubtitleTrack(Base):
    __tablename__ = "subtitle_tracks"

    id = Column(Integer, primary_key=True, index=True)

    title_id = Column(
        Integer,
        ForeignKey("titles.id"),
        nullable=False
    )

    trailer_id = Column(String(50), nullable=False)

    track_id = Column(String(100), nullable=False)

    language = Column(String(10), nullable=False)

    version = Column(Integer, nullable=False, default=1)

    is_active = Column(Boolean, nullable=False, default=True)

    source_filename = Column(String(255), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "title_id",
            "trailer_id",
            "track_id",
            "version",
            name="uq_subtitle_track_version"
        ),
        Index(
            "ix_subtitle_tracks_title_language",
            "title_id",
            "language"
        ),
    )

    def __repr__(self):
        return (
            f"<SubtitleTrack("
            f"track_id={self.track_id}, "
            f"language={self.language}, "
            f"version={self.version})>"
        )
