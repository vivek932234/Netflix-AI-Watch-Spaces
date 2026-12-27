from fastapi import APIRouter, Depends
from fastapi import HTTPException
from sqlalchemy.orm import Session, aliased

from app.database.connection import get_db
from app.core.dependencies import get_current_user
from app.models.interaction import Interaction
from app.models.user import User
from app.models.title import Title
from app.models.watch_space import WatchSpace
from app.models.watch_space_participant import WatchSpaceParticipant
from app.schemas.interaction import InteractionCreate
from app.services.recommendation_service import generate_recommendations


router = APIRouter(prefix="/recommendations", tags=["Recommendations"])


@router.post("/interactions")
def record_interaction(
    request: InteractionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    title = db.query(Title).filter(Title.id == request.title_id).first()
    if not title:
        raise HTTPException(status_code=404, detail="Title not found")

    user_membership = aliased(WatchSpaceParticipant)
    co_watch_membership = aliased(WatchSpaceParticipant)
    co_watch_user_ids = [
        row[0]
        for row in (
            db.query(co_watch_membership.user_id)
            .join(
                user_membership,
                user_membership.watch_space_id
                == co_watch_membership.watch_space_id,
            )
            .join(WatchSpace, WatchSpace.id == user_membership.watch_space_id)
            .filter(
                WatchSpace.title_id == request.title_id,
                user_membership.user_id == current_user.id,
                co_watch_membership.user_id != current_user.id,
            )
            .distinct()
            .all()
        )
    ]

    interaction = db.query(Interaction).filter(
        Interaction.user_id == current_user.id,
        Interaction.title_id == request.title_id,
    ).order_by(Interaction.created_at.desc()).first()
    if interaction:
        interaction.watched_seconds = max(
            interaction.watched_seconds,
            request.watched_seconds,
        )
        interaction.completed = interaction.completed or request.completed
        interaction.rating = request.rating or interaction.rating
        interaction.co_watch_user_ids = list(
            set(interaction.co_watch_user_ids or [])
            | set(co_watch_user_ids)
        )
    else:
        interaction = Interaction(
            user_id=current_user.id,
            title_id=request.title_id,
            watched_seconds=request.watched_seconds,
            completed=request.completed,
            rating=request.rating,
            co_watch_user_ids=co_watch_user_ids,
        )
        db.add(interaction)
    db.commit()
    db.refresh(interaction)
    return {"id": interaction.id, "status": "recorded"}


@router.get("/")
def get_recommendations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ranked = generate_recommendations(
        db,
        current_user.id,
        genre_affinity=current_user.genre_affinity,
    )
    return {
        "recommendations": [
            {
                "id": title.id,
                "name": title.name,
                "description": title.description,
                "genre": title.genre,
                "poster_path": title.poster_path,
                "vote_average": title.vote_average,
                "release_date": title.release_date,
                "reason": item["reason"],
            }
            for item in ranked
            for title in [item["title"]]
        ]
    }


@router.get("/history")
def get_watch_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    history = (
        db.query(Interaction, Title)
        .join(Title, Title.id == Interaction.title_id)
        .filter(Interaction.user_id == current_user.id)
        .order_by(Interaction.created_at.desc(), Interaction.id.desc())
        .limit(10)
        .all()
    )
    return {
        "history": [
            {
                "title_id": interaction.title_id,
                "name": title.name,
                "genre": title.genre,
                "poster_path": title.poster_path,
                "watched_seconds": interaction.watched_seconds,
                "completed": interaction.completed,
                "rating": interaction.rating,
                "created_at": interaction.created_at,
            }
            for interaction, title in history
        ]
    }
