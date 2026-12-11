
from sqlalchemy.orm import Session

from app.models.timeline_event import TimelineEvent


def get_trivia_for_timestamp(
    db: Session,
    title_id: int,
    current_seconds: int,
    trailer_id: str
):
    return (
        db.query(TimelineEvent)
        .filter(
            TimelineEvent.title_id == title_id,
            TimelineEvent.event_type == "trivia",
            TimelineEvent.ts_seconds <= current_seconds,
            TimelineEvent.payload["trailer_id"].astext == trailer_id,
            TimelineEvent.payload["source_type"].astext == "trailer_subtitle"
        )
        .order_by(TimelineEvent.ts_seconds.desc())
        .first()
    )
