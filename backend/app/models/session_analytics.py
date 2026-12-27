from sqlalchemy import Column, DateTime, ForeignKey, Integer
from sqlalchemy.sql import func

from app.database.connection import Base


class SessionAnalytics(Base):
    __tablename__ = "session_analytics"

    id = Column(Integer, primary_key=True, index=True)
    watch_space_id = Column(
        Integer,
        ForeignKey("watch_spaces.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    duration_seconds = Column(Integer, nullable=False, default=0)
    peak_concurrent_participants = Column(Integer, nullable=False, default=0)
    ai_questions_asked = Column(Integer, nullable=False, default=0)
    trivia_cards_surfaced = Column(Integer, nullable=False, default=0)
    chat_activity_volume = Column(Integer, nullable=False, default=0)
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
