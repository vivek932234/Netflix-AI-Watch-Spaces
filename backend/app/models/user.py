
from sqlalchemy import Column, Integer, String, DateTime
from sqlalchemy.sql import func

from app.database.connection import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="viewer", index=True)
    subtitle_locale = Column(String(10), nullable=False, default="en")
    genre_affinity = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
