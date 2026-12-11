
from fastapi import APIRouter, HTTPException, Query
from app.services.tmdb_service import tmdb_service

router = APIRouter(prefix="/tmdb", tags=["TMDB"])


@router.get("/movies/popular")
async def popular_movies(page: int = Query(1, ge=1)):
    try:
        return await tmdb_service.get_popular_movies(page)
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.get("/movies/search")
async def search_movies(
    query: str = Query(..., min_length=1),
    page: int = Query(1, ge=1)
):
    try:
        return await tmdb_service.search_movies(query, page)

    except Exception as e:
        print("TMDB SEARCH ERROR:", repr(e))
        print("ERROR TYPE:", type(e).__name__)

        raise HTTPException(
            status_code=502,
            detail=f"{type(e).__name__}: {repr(e)}"
        )

    
@router.get("/genres")
async def get_genres():
    try:
        return await tmdb_service.get_genres()
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.get("/movies/discover")
async def discover_movies(
    genre_id: int | None = None,
    page: int = Query(1, ge=1)
):
    try:
        return await tmdb_service.discover_movies(genre_id, page)

    except Exception as e:
        print("TMDB DISCOVER ERROR:", repr(e))
        print("ERROR TYPE:", type(e).__name__)

        if hasattr(e, "response"):
            print("STATUS CODE:", e.response.status_code)
            print("RESPONSE BODY:", e.response.text)

        raise HTTPException(
            status_code=502,
            detail=f"{type(e).__name__}: {repr(e)}"
        )

@router.get("/people/search")
async def search_people(
    query: str = Query(..., min_length=1),
    page: int = Query(1, ge=1)
):
    try:
        return await tmdb_service.search_people(query, page)

    except Exception as e:
        print("TMDB PEOPLE SEARCH ERROR:", repr(e))
        print("ERROR TYPE:", type(e).__name__)

        if hasattr(e, "response"):
            print("STATUS CODE:", e.response.status_code)
            print("RESPONSE BODY:", e.response.text)

        raise HTTPException(
            status_code=502,
            detail=f"{type(e).__name__}: {repr(e)}"
        )


@router.get("/people/{person_id}/movies")
async def person_movies(person_id: int):
    try:
        return await tmdb_service.get_person_movies(person_id)
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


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

    except Exception as e:
        print("TMDB MOVIE DETAILS ERROR:", repr(e))

        raise HTTPException(
            status_code=502,
            detail=f"{type(e).__name__}: {repr(e)}"
        )
