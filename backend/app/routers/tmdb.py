
import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from app.core.dependencies import get_current_user
from app.services.tmdb_service import tmdb_service

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/tmdb",
    tags=["TMDB"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/movies/popular")
async def popular_movies(page: int = Query(1, ge=1)):
    try:
        return await tmdb_service.get_popular_movies(page)
    except Exception:
        logger.exception("TMDB popular-movies request failed")
        raise HTTPException(
            status_code=502,
            detail="Movie catalog service is unavailable",
        )


@router.get("/movies/search")
async def search_movies(
    query: str = Query(..., min_length=1),
    page: int = Query(1, ge=1)
):
    try:
        return await tmdb_service.search_movies(query, page)

    except Exception:
        logger.exception("TMDB movie-search request failed")
        raise HTTPException(
            status_code=502,
            detail="Movie catalog service is unavailable",
        )

    
@router.get("/genres")
async def get_genres():
    try:
        return await tmdb_service.get_genres()
    except Exception:
        logger.exception("TMDB genre request failed")
        raise HTTPException(
            status_code=502,
            detail="Movie catalog service is unavailable",
        )


@router.get("/movies/discover")
async def discover_movies(
    genre_id: int | None = None,
    page: int = Query(1, ge=1)
):
    try:
        return await tmdb_service.discover_movies(genre_id, page)

    except Exception:
        logger.exception("TMDB movie-discovery request failed")
        raise HTTPException(
            status_code=502,
            detail="Movie catalog service is unavailable",
        )

@router.get("/people/search")
async def search_people(
    query: str = Query(..., min_length=1),
    page: int = Query(1, ge=1)
):
    try:
        return await tmdb_service.search_people(query, page)

    except Exception:
        logger.exception("TMDB people-search request failed")
        raise HTTPException(
            status_code=502,
            detail="Movie catalog service is unavailable",
        )


@router.get("/people/{person_id}/movies")
async def person_movies(person_id: int):
    try:
        return await tmdb_service.get_person_movies(person_id)
    except Exception:
        logger.exception("TMDB person-movies request failed")
        raise HTTPException(
            status_code=502,
            detail="Movie catalog service is unavailable",
        )


@router.get("/movies/{movie_id}")
async def movie_details(movie_id: int):
    try:
        data = await tmdb_service.get_movie_details(movie_id)

        videos = data.get("videos", {}).get("results", [])

        trailers = [
            video for video in videos
            if video.get("site") == "YouTube"
            and video.get("type") == "Trailer"
        ]

        official_trailer = next(
            (video for video in trailers if video.get("official")),
            None
        )

        selected_trailer = official_trailer or (
            trailers[0] if trailers else None
        )

        data["trailer"] = selected_trailer

        data["trailer_url"] = (
            f"https://www.youtube.com/embed/{selected_trailer['key']}"
            if selected_trailer else None
        )

        return data

    except Exception:
        logger.exception("TMDB movie-details request failed")
        raise HTTPException(
            status_code=502,
            detail="Movie catalog service is unavailable",
        )
