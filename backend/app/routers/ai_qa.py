
import logging
import time
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.core.dependencies import get_current_user
from app.models.watch_space import WatchSpace
from app.models.watch_space_participant import WatchSpaceParticipant
from app.models.title import Title
from app.models.timeline_event import TimelineEvent

from app.services.ai_qa_service import answer_movie_question
from app.models.ai_activity import AIQuestion


router = APIRouter(
    prefix="/watch-spaces",
    tags=["AI Co-Pilot"]
)
logger = logging.getLogger(__name__)


class AIQuestionRequest(BaseModel):
    currentTs: int = Field(ge=0)
    question: str = Field(min_length=3, max_length=500)

    @field_validator("question")
    @classmethod
    def normalize_question(cls, value: str) -> str:
        question = value.strip()
        if len(question) < 3:
            raise ValueError("Question must contain at least 3 non-whitespace characters")
        return question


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

    request_id = uuid.uuid4().hex
    started_at = time.perf_counter()
    logger.info(
        "ai_question_received",
        extra={
            "request_id": request_id,
            "room_id": room_id,
            "user_id": current_user.id,
            "title_id": title.id,
        },
    )

    events = db.query(TimelineEvent).filter(
        TimelineEvent.title_id == title.id,
        TimelineEvent.ts_seconds <= request.currentTs,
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

        db.add(
            AIQuestion(
                watch_space_id=room_id,
                user_id=current_user.id,
                current_ts_seconds=request.currentTs,
                question=request.question.strip(),
                answer=result["answer"],
                source_event_ids=[
                    source["event_id"] for source in result["source_events"]
                ],
            )
        )
        db.commit()

        logger.info(
            "ai_question_completed",
            extra={
                "request_id": request_id,
                "room_id": room_id,
                "user_id": current_user.id,
                "source_event_count": len(result["source_events"]),
                "latency_ms": round((time.perf_counter() - started_at) * 1000, 2),
            },
        )
        return {
            "answer": result["answer"],
            "sourceEvents": result["source_events"],
            "generatedAt": datetime.now(timezone.utc).isoformat()
        }

    except Exception:
        logger.exception(
            "ai_question_failed",
            extra={
                "request_id": request_id,
                "room_id": room_id,
                "user_id": current_user.id,
                "latency_ms": round((time.perf_counter() - started_at) * 1000, 2),
            },
        )
        raise HTTPException(
            502,
            "AI answer generation failed. Check backend logs."
        )
