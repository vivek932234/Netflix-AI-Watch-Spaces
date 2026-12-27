
from sqlalchemy import Column, Float, Index, Integer, String, Text, UniqueConstraint
from app.database.connection import Base


class Title(Base):
    __tablename__ = "titles"

    id = Column(Integer, primary_key=True, index=True)

    # Existing movie information
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    duration_seconds = Column(Integer, nullable=False)
    video_asset_url = Column(String(500), nullable=True)
    genre = Column(String(100), nullable=True)

    # TMDB metadata
    tmdb_id = Column(Integer, nullable=True)
    poster_path = Column(String(500), nullable=True)
    backdrop_path = Column(String(500), nullable=True)
    release_date = Column(String(20), nullable=True)
    vote_average = Column(Float, nullable=True)
    trailer_url = Column(String(500), nullable=True)

    __table_args__ = (
        UniqueConstraint("tmdb_id", name="titles_tmdb_id_key"),
        Index("ix_titles_tmdb_id", "tmdb_id"),
    )

    def __repr__(self):
        return f"<Title(name={self.name})>"
