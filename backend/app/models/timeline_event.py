
from sqlalchemy import Column, Integer, String, ForeignKey, Index
from sqlalchemy.dialects.postgresql import JSONB

from app.database.connection import Base


class TimelineEvent(Base):
    __tablename__ = "timeline_events"

    id = Column(Integer, primary_key=True, index=True)

    title_id = Column(
        Integer,
        ForeignKey("titles.id"),
        nullable=False
    )

    ts_seconds = Column(Integer, nullable=False)

    event_type = Column(String(50), nullable=False)

    payload = Column(JSONB, nullable=False)

    __table_args__ = (
        Index(
            "ix_timeline_events_title_timestamp",
            "title_id",
            "ts_seconds"
        ),
    )

    def __repr__(self):
        return (
            f"<TimelineEvent("
            f"title_id={self.title_id}, "
            f"event_type={self.event_type}, "
            f"ts_seconds={self.ts_seconds})>"
        )
