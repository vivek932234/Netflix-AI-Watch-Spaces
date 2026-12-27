
from sqlalchemy import (
    Column,
    Integer,
    String,
    ForeignKey,
    Boolean,
    DateTime,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database.connection import Base


class WatchSpace(Base):
    __tablename__ = "watch_spaces"

    id = Column(Integer, primary_key=True, index=True)

    room_name = Column(String(255), nullable=False)

    invite_code = Column(String(20), unique=True, index=True, nullable=False)

    title_id = Column(Integer, ForeignKey("titles.id"), nullable=True)

    host_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    status = Column(String(20), default="scheduled", nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=True)

    max_participants = Column(Integer, default=25, nullable=False)

    is_private = Column(Boolean, default=True, nullable=False)
    is_locked = Column(Boolean, default=False, nullable=False)

    ai_verbosity = Column(String(20), default="normal")

    voting_enabled = Column(Boolean, default=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    ended_at = Column(DateTime(timezone=True), nullable=True)

    title = relationship("Title")

    host = relationship("User")

    participants = relationship(
        "WatchSpaceParticipant",
        back_populates="watch_space",
        cascade="all, delete-orphan",
    )

    def __repr__(self):
        return f"<WatchSpace(room_name={self.room_name})>"
