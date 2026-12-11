
import secrets
import string

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import datetime, timezone

from app.database.connection import get_db
from app.core.dependencies import get_current_user
from app.models import Title, WatchSpace, WatchSpaceParticipant
from app.schemas.watch_space import (
    WatchSpaceCreate,
    WatchSpaceResponse, 
    WatchSpaceJoin,
    WatchSpaceJoinResponse,
)

router = APIRouter(
    prefix="/watch-spaces",
    tags=["Watch Spaces"]
)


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

    # Generate unique invite code
    invite_code = generate_invite_code(db)

    # Create new Watch Space
    new_room = WatchSpace(
        room_name=room_data.room_name,
        invite_code=invite_code,
        title_id=room_data.title_id,
        host_user_id=current_user.id,
        max_participants=room_data.max_participants,
        is_private=room_data.is_private,
        ai_verbosity=room_data.ai_verbosity,
        voting_enabled=room_data.voting_enabled,
        status="scheduled"
    )

    try:
        db.add(new_room)
        db.flush()

        # Automatically add host as first participant
        host_participant = WatchSpaceParticipant(
            watch_space_id=new_room.id,
            user_id=current_user.id
        )

        db.add(host_participant)

        db.commit()
        db.refresh(new_room)

        return new_room

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create Watch Space"
        )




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
    # Find all active rooms where the user is the host
    # or an active participant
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
                &
                (WatchSpaceParticipant.left_at.is_(None))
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

        result.append({
            "id": room.id,
            "room_name": room.room_name,
            "invite_code": room.invite_code,
            "title_id": room.title_id,
            "title_name": title.name if title else None,
            "host_user_id": room.host_user_id,
            "status": room.status,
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

    try:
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
