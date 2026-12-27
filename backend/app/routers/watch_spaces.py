
import secrets
import string
import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import datetime, timezone

from app.database.connection import get_db
from app.core.dependencies import get_current_user
from app.models import (
    Title,
    WatchSpace,
    WatchSpaceParticipant,
    ChatMessage,
)
from app.models.ai_activity import AIQuestion
from app.models.session_analytics import SessionAnalytics
from app.services.websocket_manager import manager
from app.services.tmdb_service import tmdb_service
from app.schemas.watch_space import (
    WatchSpaceCreate,
    WatchSpaceFromTMDBCreate,
    WatchSpaceResponse, 
    WatchSpaceJoin,
    WatchSpaceJoinResponse,
)

router = APIRouter(
    prefix="/watch-spaces",
    tags=["Watch Spaces"]
)
logger = logging.getLogger(__name__)


def generate_invite_code(db: Session):
    characters = string.ascii_uppercase + string.digits

    for _ in range(10):
        code = "NX-" + "".join(
            secrets.choice(characters) for _ in range(6)
        )

        existing_room = db.query(WatchSpace).filter(
            WatchSpace.invite_code == code
        ).first()

        if not existing_room:
            return code

    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Could not generate a unique invite code"
    )


def _persist_watch_space(room_data, title_id, db, current_user):
    new_room = WatchSpace(
        room_name=room_data.room_name,
        invite_code=generate_invite_code(db),
        title_id=title_id,
        host_user_id=current_user.id,
        max_participants=room_data.max_participants,
        is_private=room_data.is_private,
        ai_verbosity=room_data.ai_verbosity,
        voting_enabled=room_data.voting_enabled,
        status="scheduled",
    )
    try:
        db.add(new_room)
        db.flush()
        db.add(
            WatchSpaceParticipant(
                watch_space_id=new_room.id,
                user_id=current_user.id,
            )
        )
        db.commit()
        db.refresh(new_room)
        return new_room
    except Exception:
        db.rollback()
        logger.exception("Failed to create Watch Space for user %s", current_user.id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create Watch Space",
        )



@router.post(
    "/",
    response_model=WatchSpaceResponse,
    status_code=status.HTTP_201_CREATED
)
def create_watch_space(
    room_data: WatchSpaceCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    # Validate movie only if a movie ID is provided
    if room_data.title_id is not None:
        title = db.query(Title).filter(
            Title.id == room_data.title_id
        ).first()

        if not title:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Title not found"
            )

    return _persist_watch_space(
        room_data,
        room_data.title_id,
        db,
        current_user,
    )


@router.post(
    "/from-tmdb",
    response_model=WatchSpaceResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_watch_space_from_tmdb(
    room_data: WatchSpaceFromTMDBCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    try:
        movie_data = await tmdb_service.get_movie_details(room_data.tmdb_id)
    except Exception:
        logger.exception("Unable to retrieve TMDB movie %s", room_data.tmdb_id)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to retrieve movie details from TMDB",
        )

    if movie_data.get("id") != room_data.tmdb_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Movie not found on TMDB",
        )

    try:
        title = db.query(Title).filter(
            Title.tmdb_id == room_data.tmdb_id
        ).first()
        is_new_title = title is None
        if is_new_title:
            title = Title(
                name=movie_data.get("title") or "Untitled",
                duration_seconds=(movie_data.get("runtime") or 0) * 60,
                tmdb_id=room_data.tmdb_id,
            )

        title.name = movie_data.get("title") or title.name
        title.description = movie_data.get("overview")
        title.duration_seconds = (movie_data.get("runtime") or 0) * 60
        title.poster_path = movie_data.get("poster_path")
        title.backdrop_path = movie_data.get("backdrop_path")
        title.release_date = movie_data.get("release_date")
        title.vote_average = movie_data.get("vote_average")
        title.trailer_url = movie_data.get("trailer_url")
        title.genre = ", ".join(
            genre.get("name", "")
            for genre in movie_data.get("genres", [])
            if genre.get("name")
        ) or None

        if is_new_title:
            db.add(title)
        db.flush()
    except Exception:
        db.rollback()
        logger.exception("Unable to prepare TMDB title %s", room_data.tmdb_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to prepare selected movie",
        )

    return _persist_watch_space(room_data, title.id, db, current_user)




@router.post(
    "/join",
    response_model=WatchSpaceJoinResponse
)
def join_watch_space(
    join_data: WatchSpaceJoin,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    # Find room using invite code
    room = db.query(WatchSpace).filter(
        WatchSpace.invite_code == join_data.invite_code.upper()
    ).first()

    if not room:
        raise HTTPException(
            status_code=404,
            detail="Invalid invite code"
        )

    if room.status == "ended":
        raise HTTPException(
            status_code=400,
            detail="This Watch Space has ended"
        )

    if room.is_locked and room.host_user_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="This Watch Space is locked",
        )

    # Check whether user is already an active participant
    existing_participant = db.query(WatchSpaceParticipant).filter(
        WatchSpaceParticipant.watch_space_id == room.id,
        WatchSpaceParticipant.user_id == current_user.id,
        WatchSpaceParticipant.left_at.is_(None)
    ).first()

    if existing_participant:
        return {
            "message": "You are already in this Watch Space",
            "watch_space_id": room.id,
            "room_name": room.room_name
        }

    # Check active participant count
    participant_count = db.query(WatchSpaceParticipant).filter(
        WatchSpaceParticipant.watch_space_id == room.id,
        WatchSpaceParticipant.left_at.is_(None)
    ).count()

    if participant_count >= room.max_participants:
        raise HTTPException(
            status_code=400,
            detail="Watch Space has reached maximum capacity"
        )

    new_participant = WatchSpaceParticipant(
        watch_space_id=room.id,
        user_id=current_user.id
    )

    try:
        db.add(new_participant)
        db.flush()
        if room.status == "live":
            participant_count = db.query(WatchSpaceParticipant).filter(
                WatchSpaceParticipant.watch_space_id == room.id,
                WatchSpaceParticipant.left_at.is_(None),
            ).count()
            analytics = db.query(SessionAnalytics).filter(
                SessionAnalytics.watch_space_id == room.id
            ).first()
            if analytics is None:
                analytics = SessionAnalytics(
                    watch_space_id=room.id,
                    peak_concurrent_participants=participant_count,
                )
                db.add(analytics)
            else:
                analytics.peak_concurrent_participants = max(
                    analytics.peak_concurrent_participants,
                    participant_count,
                )
        db.commit()

        return {
            "message": "Successfully joined Watch Space",
            "watch_space_id": room.id,
            "room_name": room.room_name
        }

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to join Watch Space"
        )


@router.get("/my-rooms")
def get_my_watch_spaces(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    # Include past memberships for dashboard history and analytics.
    rooms = (
        db.query(WatchSpace)
        .outerjoin(
            WatchSpaceParticipant,
            WatchSpaceParticipant.watch_space_id == WatchSpace.id
        )
        .filter(
            (WatchSpace.host_user_id == current_user.id)
            |
            (
                (WatchSpaceParticipant.user_id == current_user.id)
            )
        )
        .distinct()
        .all()
    )

    result = []

    for room in rooms:
        title = db.query(Title).filter(
            Title.id == room.title_id
        ).first()

        participant_count = db.query(
            WatchSpaceParticipant
        ).filter(
            WatchSpaceParticipant.watch_space_id == room.id,
            WatchSpaceParticipant.left_at.is_(None)
        ).count()
        active_membership = db.query(WatchSpaceParticipant).filter(
            WatchSpaceParticipant.watch_space_id == room.id,
            WatchSpaceParticipant.user_id == current_user.id,
            WatchSpaceParticipant.left_at.is_(None),
        ).first()

        result.append({
            "id": room.id,
            "room_name": room.room_name,
            "invite_code": room.invite_code,
            "title_id": room.title_id,
            "title_name": title.name if title else None,
            "host_user_id": room.host_user_id,
            "is_member": (
                room.host_user_id == current_user.id
                or active_membership is not None
            ),
            "status": room.status,
            "created_at": room.created_at,
            "ended_at": room.ended_at,
            "max_participants": room.max_participants,
            "participant_count": participant_count,
            "is_private": room.is_private,
            "ai_verbosity": room.ai_verbosity,
            "voting_enabled": room.voting_enabled
        })

    return {
        "total": len(result),
        "rooms": result
    }


@router.post("/{room_id}/start")
def start_watch_space(
    room_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    # Find the Watch Space
    room = db.query(WatchSpace).filter(
        WatchSpace.id == room_id
    ).first()

    if not room:
        raise HTTPException(
            status_code=404,
            detail="Watch Space not found"
        )

    # Only the host can start the room
    if room.host_user_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="Only the host can start this Watch Space"
        )

    # Room must be scheduled
    if room.status != "scheduled":
        raise HTTPException(
            status_code=400,
            detail=f"Cannot start a room with status '{room.status}'"
        )

    room.status = "live"
    room.started_at = datetime.now(timezone.utc)

    try:
        participant_count = db.query(WatchSpaceParticipant).filter(
            WatchSpaceParticipant.watch_space_id == room_id,
            WatchSpaceParticipant.left_at.is_(None),
        ).count()
        analytics = db.query(SessionAnalytics).filter(
            SessionAnalytics.watch_space_id == room_id
        ).first()
        if analytics is None:
            analytics = SessionAnalytics(
                watch_space_id=room_id,
                peak_concurrent_participants=participant_count,
            )
            db.add(analytics)
        else:
            analytics.peak_concurrent_participants = max(
                analytics.peak_concurrent_participants,
                participant_count,
            )
        db.commit()
        db.refresh(room)

        return {
            "message": "Watch Space started successfully",
            "room_id": room.id,
            "status": room.status
        }

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to start Watch Space"
        )


@router.post("/{room_id}/end")
def end_watch_space(
    room_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    # Find the Watch Space
    room = db.query(WatchSpace).filter(
        WatchSpace.id == room_id
    ).first()

    if not room:
        raise HTTPException(
            status_code=404,
            detail="Watch Space not found"
        )

    # Only the host can end the room
    if room.host_user_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="Only the host can end this Watch Space"
        )

    # Only live rooms can be ended
    if room.status != "live":
        raise HTTPException(
            status_code=400,
            detail=f"Cannot end a room with status '{room.status}'"
        )

    room.status = "ended"
    room.ended_at = datetime.now(timezone.utc)

    try:
        started_at = room.started_at or room.created_at or room.ended_at
        if started_at.tzinfo is None:
            started_at = started_at.replace(tzinfo=timezone.utc)
        duration_seconds = max(0, int((room.ended_at - started_at).total_seconds()))
        analytics = db.query(SessionAnalytics).filter(
            SessionAnalytics.watch_space_id == room.id
        ).first()
        if not analytics:
            analytics = SessionAnalytics(
                watch_space_id=room.id,
                peak_concurrent_participants=0,
            )
            db.add(analytics)

        analytics.duration_seconds = duration_seconds
        participant_count = db.query(WatchSpaceParticipant).filter(
            WatchSpaceParticipant.watch_space_id == room_id,
            WatchSpaceParticipant.left_at.is_(None),
        ).count()
        analytics.peak_concurrent_participants = max(
            analytics.peak_concurrent_participants,
            participant_count,
        )
        analytics.ai_questions_asked = db.query(AIQuestion).filter(
            AIQuestion.watch_space_id == room_id
        ).count()
        analytics.chat_activity_volume = db.query(ChatMessage).filter(
            ChatMessage.watch_space_id == room_id
        ).count()
        db.commit()
        db.refresh(room)

        return {
            "message": "Watch Space ended successfully",
            "room_id": room.id,
            "status": room.status,
            "ended_at": room.ended_at
        }

    except Exception:
        db.rollback()
        logger.exception("Failed to end Watch Space %s", room_id)
        raise HTTPException(
            status_code=500,
            detail="Failed to end Watch Space"
        )


@router.get("/{room_id}")
def get_watch_space(
    room_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    # Find Watch Space
    room = db.query(WatchSpace).filter(
        WatchSpace.id == room_id
    ).first()

    if not room:
        raise HTTPException(
            status_code=404,
            detail="Watch Space not found"
        )

    participant = db.query(WatchSpaceParticipant).filter(
        WatchSpaceParticipant.watch_space_id == room_id,
        WatchSpaceParticipant.user_id == current_user.id,
        WatchSpaceParticipant.left_at.is_(None),
    ).first()
    if room.host_user_id != current_user.id and not participant:
        raise HTTPException(
            status_code=403,
            detail="You are not an active member of this Watch Space",
        )

    # Find associated movie
    title = db.query(Title).filter(
        Title.id == room.title_id
    ).first()

    # Count active participants
    participant_count = db.query(WatchSpaceParticipant).filter(
        WatchSpaceParticipant.watch_space_id == room.id,
        WatchSpaceParticipant.left_at.is_(None)
    ).count()

    return {
        "id": room.id,
        "room_name": room.room_name,
        "invite_code": room.invite_code,
       "title_id": room.title_id,
"title_name": title.name if title else None,
"title_duration_seconds": title.duration_seconds if title else None,
"video_asset_url": title.video_asset_url if title else None,
"trailer_url": title.trailer_url if title else None,
"poster_path": title.poster_path if title else None,
"host_user_id": room.host_user_id,
        "status": room.status,
        "max_participants": room.max_participants,
        "participant_count": participant_count,
        "is_private": room.is_private,
        "ai_verbosity": room.ai_verbosity,
        "voting_enabled": room.voting_enabled
    }


@router.post("/{room_id}/leave")
def leave_watch_space(
    room_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    room = db.query(WatchSpace).filter(WatchSpace.id == room_id).first()
    if not room:
        raise HTTPException(404, "Watch Space not found")

    participant = db.query(WatchSpaceParticipant).filter(
        WatchSpaceParticipant.watch_space_id == room_id,
        WatchSpaceParticipant.user_id == current_user.id,
        WatchSpaceParticipant.left_at.is_(None),
    ).first()
    if not participant:
        raise HTTPException(400, "You are not an active participant")

    participant.left_at = datetime.now(timezone.utc)
    db.commit()
    return {"message": "Left Watch Space successfully"}


@router.get("/{room_id}/analytics")
def get_watch_space_analytics(
    room_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    room = db.query(WatchSpace).filter(WatchSpace.id == room_id).first()
    if not room:
        raise HTTPException(404, "Watch Space not found")

    participant_query = db.query(WatchSpaceParticipant).filter(
        WatchSpaceParticipant.watch_space_id == room_id,
        WatchSpaceParticipant.user_id == current_user.id,
    )
    if room.status != "ended":
        participant_query = participant_query.filter(
            WatchSpaceParticipant.left_at.is_(None)
        )
    participant = participant_query.first()
    if room.host_user_id != current_user.id and not participant:
        raise HTTPException(403, "You are not a member of this Watch Space")

    analytics = db.query(SessionAnalytics).filter(
        SessionAnalytics.watch_space_id == room_id
    ).first()
    participant_count = db.query(WatchSpaceParticipant).filter(
        WatchSpaceParticipant.watch_space_id == room_id,
        WatchSpaceParticipant.left_at.is_(None),
    ).count()
    ai_question_count = db.query(AIQuestion).filter(
        AIQuestion.watch_space_id == room_id
    ).count()
    chat_message_count = db.query(ChatMessage).filter(
        ChatMessage.watch_space_id == room_id
    ).count()
    duration_seconds = 0
    if room.started_at:
        now = room.ended_at or datetime.now(timezone.utc)
        started_at = room.started_at
        if started_at.tzinfo is None:
            started_at = started_at.replace(tzinfo=timezone.utc)
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)
        duration_seconds = max(0, int((now - started_at).total_seconds()))

    if not analytics:
        analytics = SessionAnalytics(
            watch_space_id=room_id,
            duration_seconds=duration_seconds,
            peak_concurrent_participants=participant_count,
            ai_questions_asked=ai_question_count,
            chat_activity_volume=chat_message_count,
        )
        db.add(analytics)
    else:
        analytics.duration_seconds = duration_seconds or analytics.duration_seconds
        analytics.peak_concurrent_participants = max(
            analytics.peak_concurrent_participants,
            participant_count,
        )
        analytics.ai_questions_asked = ai_question_count
        analytics.chat_activity_volume = chat_message_count
    db.commit()
    db.refresh(analytics)

    return {
        "watch_space_id": room_id,
        "duration_seconds": analytics.duration_seconds,
        "peak_concurrent_participants": analytics.peak_concurrent_participants,
        "ai_questions_asked": analytics.ai_questions_asked,
        "trivia_cards_surfaced": analytics.trivia_cards_surfaced,
        "chat_activity_volume": analytics.chat_activity_volume,
    }
