from collections import Counter
from sqlalchemy import func
from sqlalchemy.orm import Session, aliased

from app.models.interaction import Interaction
from app.models.title import Title
from app.models.watch_space import WatchSpace
from app.models.watch_space_participant import WatchSpaceParticipant


def generate_recommendations(
    db: Session,
    user_id: int,
    limit: int = 10,
    genre_affinity: str | None = None,
):
    interactions = db.query(Interaction).filter(
        Interaction.user_id == user_id
    ).all()

    watched_title_ids = {item.title_id for item in interactions}
    genre_scores = Counter()
    interacted_titles = {
        title.id: title
        for title in db.query(Title).filter(
            Title.id.in_(watched_title_ids)
        ).all()
    } if watched_title_ids else {}

    for item in interactions:
        title = interacted_titles.get(item.title_id)
        if title and title.genre:
            weight = 1.0 + min(item.watched_seconds / 1800, 1.0)
            if item.completed:
                weight += 1.0
            if item.rating:
                weight += item.rating / 5.0
            for genre in title.genre.split(","):
                normalized_genre = genre.strip().casefold()
                if normalized_genre:
                    genre_scores[normalized_genre] += weight

    for genre in (genre_affinity or "").split(","):
        if genre.strip():
            genre_scores[genre.strip().casefold()] += 1.0

    candidates = db.query(Title).filter(
        Title.id.notin_(watched_title_ids) if watched_title_ids else True
    ).all()

    user_membership = aliased(WatchSpaceParticipant)
    co_watch_membership = aliased(WatchSpaceParticipant)
    co_watched_ids = {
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
                user_membership.user_id == user_id,
                co_watch_membership.user_id != user_id,
            )
            .distinct()
            .all()
        )
    }
    co_watch_counts = Counter()
    if co_watched_ids:
        for title_id, count in (
            db.query(Interaction.title_id, func.count(Interaction.id))
            .filter(
                Interaction.user_id.in_(co_watched_ids),
                Interaction.title_id.notin_(watched_title_ids)
                if watched_title_ids else True,
            )
            .group_by(Interaction.title_id)
            .all()
        ):
            co_watch_counts[title_id] = count

    ranked = []
    for title in candidates:
        genres = {
            genre.strip().casefold()
            for genre in (title.genre or "").split(",")
            if genre.strip()
        }
        content_score = sum(genre_scores[genre] for genre in genres)
        co_watch_score = co_watch_counts[title.id] * 1.5
        rating_score = (title.vote_average or 0.0) / 10.0
        poster_score = 0.1 if title.poster_path else 0.0
        total = content_score + co_watch_score + rating_score + poster_score
        ranked.append((total, title))

    ranked.sort(
        key=lambda pair: (
            pair[0],
            pair[1].vote_average or 0.0,
            bool(pair[1].poster_path),
            pair[1].name.casefold(),
        ),
        reverse=True,
    )
    return [
        {
            "title": title,
            "score": round(score, 3),
            "reason": (
                "Based on your genres and watch activity"
                if interactions or genre_affinity
                else "Popular picks to get you started"
            ),
        }
        for score, title in ranked[:limit]
    ]
