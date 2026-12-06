
from sqlalchemy import Column, Integer, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database.connection import Base


class WatchSpaceParticipant(Base):
    __tablename__ = "watch_space_participants"

    id = Column(Integer, primary_key=True, index=True)

    watch_space_id = Column(
        Integer,
        ForeignKey("watch_spaces.id"),
        nullable=False,
    )

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
    )

    joined_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    left_at = Column(DateTime(timezone=True), nullable=True)

    watch_space = relationship(
        "WatchSpace",
        back_populates="participants",
    )

    user = relationship("User")
