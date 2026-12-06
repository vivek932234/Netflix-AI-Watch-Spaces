
from sqlalchemy import Column, Integer, String, Text
from app.database.connection import Base


class Title(Base):
    __tablename__ = "titles"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String(255), nullable=False)

    description = Column(Text, nullable=True)

    duration_seconds = Column(Integer, nullable=False)

    video_asset_url = Column(String(500), nullable=True)

    genre = Column(String(100), nullable=True)

    def __repr__(self):
        return f"<Title(name={self.name})>"
