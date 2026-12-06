from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models import WatchSpace, WatchSpaceParticipant, ChatMessage
from app.schemas.chat_message import ChatMessageResponse
from app.core.dependencies import get_current_user

router = APIRouter(
    prefix="/watch-spaces",
    tags=["Chat"]
)


@router.get("/{room_id}/messages", response_model=list[ChatMessageResponse])
def get_chat_messages(
    room_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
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
        WatchSpaceParticipant.left_at.is_(None)
    ).first()

    if not participant and room.host_user_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="You are not a member of this Watch Space"
        )

    messages = db.query(ChatMessage).filter(
        ChatMessage.watch_space_id == room_id
    ).order_by(
        ChatMessage.created_at.asc()
    ).all()

    return messages