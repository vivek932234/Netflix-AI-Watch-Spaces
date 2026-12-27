from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.core.dependencies import get_current_user
from app.models import (
    WatchSpace,
    WatchSpaceParticipant,
)
from app.models.narrative_variation import (
    NarrativeVariation,
    VariationOption,
    VariationVote,
)
from app.services.websocket_manager import manager


router = APIRouter(prefix="/watch-spaces", tags=["Narrative Variations"])
from pydantic import BaseModel, Field
from app.core.dependencies import require_role


class VariationCreate(BaseModel):
    title_id: int = Field(gt=0)
    ts_seconds: int = Field(ge=0)
    label: str = Field(min_length=1, max_length=255)
    options: list[str] = Field(min_length=2, max_length=10)


@router.get("/{room_id}/variations")
def list_variations(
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
    if room.host_user_id != current_user.id and not participant:
        raise HTTPException(403, "You are not a member of this Watch Space")

    variations = db.query(NarrativeVariation).filter(
        NarrativeVariation.title_id == room.title_id
    ).order_by(NarrativeVariation.ts_seconds.asc()).all()
    result = []
    for variation in variations:
        options = db.query(VariationOption).filter(
            VariationOption.variation_id == variation.id
        ).all()
        result.append({
            "id": variation.id,
            "ts_seconds": variation.ts_seconds,
            "label": variation.label,
            "status": variation.status,
            "closes_at": variation.closes_at,
            "winning_option_id": variation.winning_option_id,
            "options": [
                {"id": option.id, "label": option.label}
                for option in options
            ],
        })
    return {"variations": result}


@router.post("/{room_id}/variations/{variation_id}/open")
async def open_variation_vote(
    room_id: int,
    variation_id: int,
    duration_seconds: int = 30,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    room = db.query(WatchSpace).filter(WatchSpace.id == room_id).first()
    if not room or room.host_user_id != current_user.id:
        raise HTTPException(403, "Only the host can open a variation vote")

    variation = db.query(NarrativeVariation).filter(
        NarrativeVariation.id == variation_id,
        NarrativeVariation.title_id == room.title_id,
    ).first()
    if not variation:
        raise HTTPException(404, "Variation not found")

    duration_seconds = min(max(duration_seconds, 5), 300)
    variation.status = "open"
    variation.closes_at = datetime.now(timezone.utc) + timedelta(
        seconds=duration_seconds
    )
    db.commit()

    options = db.query(VariationOption).filter(
        VariationOption.variation_id == variation_id
    ).all()
    result = {
        "variation_id": variation.id,
        "status": variation.status,
        "closes_at": variation.closes_at.isoformat(),
        "options": [
            {"id": option.id, "label": option.label}
            for option in options
        ],
    }
    await manager.broadcast(
        {
            "type": "variation_vote_open",
            "room_id": room_id,
            "variation_id": variation.id,
            "options": result["options"],
            "closes_at": result["closes_at"],
        },
        room_id,
    )
    return result


@router.post("/{room_id}/variations/{variation_id}/vote")
def cast_variation_vote(
    room_id: int,
    variation_id: int,
    option_id: int,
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
    if room.host_user_id != current_user.id and not participant:
        raise HTTPException(403, "You are not an active participant")

    variation = db.query(NarrativeVariation).filter(
        NarrativeVariation.id == variation_id
    ).first()
    if not variation or variation.status != "open":
        raise HTTPException(400, "Variation vote is not open")
    if (
        variation.closes_at
        and variation.closes_at.replace(tzinfo=timezone.utc)
        <= datetime.now(timezone.utc)
    ):
        raise HTTPException(400, "Variation vote has closed")

    option = db.query(VariationOption).filter(
        VariationOption.id == option_id,
        VariationOption.variation_id == variation_id,
    ).first()
    if not option:
        raise HTTPException(404, "Variation option not found")

    existing = db.query(VariationVote).filter(
        VariationVote.variation_id == variation_id,
        VariationVote.user_id == current_user.id,
    ).first()
    if existing:
        raise HTTPException(409, "You have already voted in this variation")
    db.add(
        VariationVote(
            variation_id=variation_id,
            option_id=option_id,
            user_id=current_user.id,
        )
    )
    db.commit()
    return {"status": "vote_recorded", "option_id": option_id}


@router.post("/{room_id}/variations/{variation_id}/close")
async def close_variation_vote(
    room_id: int,
    variation_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    room = db.query(WatchSpace).filter(WatchSpace.id == room_id).first()
    if not room or room.host_user_id != current_user.id:
        raise HTTPException(403, "Only the host can close a variation vote")

    variation = db.query(NarrativeVariation).filter(
        NarrativeVariation.id == variation_id
    ).first()
    if not variation:
        raise HTTPException(404, "Variation not found")

    options = db.query(VariationOption).filter(
        VariationOption.variation_id == variation_id
    ).order_by(VariationOption.id.asc()).all()
    vote_counts = {
        option.id: db.query(VariationVote).filter(
            VariationVote.variation_id == variation_id,
            VariationVote.option_id == option.id,
        ).count()
        for option in options
    }
    winning_option_id = min(
        vote_counts,
        key=lambda option_id: (-vote_counts[option_id], option_id),
        default=None,
    )
    variation.status = "closed"
    variation.winning_option_id = winning_option_id
    db.commit()

    result = {
        "variation_id": variation_id,
        "winning_option_id": winning_option_id,
        "vote_counts": vote_counts,
    }
    await manager.broadcast(
        {
            "type": "variation_applied",
            "room_id": room_id,
            "variation_id": variation_id,
            "winning_option_id": winning_option_id,
        },
        room_id,
    )
    return result
