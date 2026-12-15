
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.core.dependencies import get_current_user
from app.models.watch_space import WatchSpace
from app.models.watch_space_participant import WatchSpaceParticipant
from app.models.title import Title
from app.models.timeline_event import TimelineEvent

from app.services.ai_qa_service import answer_movie_question


router = APIRouter(
    prefix="/watch-spaces",
    tags=["AI Co-Pilot"]
)


class AIQuestionRequest(BaseModel):
    currentTs: int = Field(ge=0)
    question: str = Field(min_length=3, max_length=500)


@router.post("/{room_id}/ai/ask")
async def ask_ai_question(
    room_id: int,
    request: AIQuestionRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    room = db.query(WatchSpace).filter(
        WatchSpace.id == room_id
    ).first()

    if not room:
        raise HTTPException(404, "Watch Space not found")

    participant = db.query(WatchSpaceParticipant).filter(
        WatchSpaceParticipant.watch_space_id == room_id,
        WatchSpaceParticipant.user_id == current_user.id,
        WatchSpaceParticipant.left_at.is_(None)
    ).first()

    if room.host_user_id != current_user.id and not participant:
        raise HTTPException(
            403,
            "You must be an active Watch Space participant"
        )

    if not room.title_id:
        raise HTTPException(
            400,
            "No movie is selected in this Watch Space"
        )

    title = db.query(Title).filter(
        Title.id == room.title_id
    ).first()

    if not title:
        raise HTTPException(404, "Movie not found")

    events = db.query(TimelineEvent).filter(
    TimelineEvent.title_id == title.id,
    TimelineEvent.event_type.in_(["subtitle", "trivia"]),
    TimelineEvent.ts_seconds <= request.currentTs
).order_by(
    TimelineEvent.ts_seconds.desc()
).limit(100).all()

    events.reverse()

    try:
        result = await answer_movie_question(
            movie_title=title.name,
            current_seconds=request.currentTs,
            question=request.question.strip(),
            timeline_events=events
        )

        return {
            "answer": result["answer"],
            "sourceEvents": result["source_events"],
            "generatedAt": datetime.now(timezone.utc).isoformat()
        }

    except Exception as error:
        print("AI Q&A ERROR:", repr(error))
        raise HTTPException(
            502,
            "AI answer generation failed. Check backend logs."
        )
