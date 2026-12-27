
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.title import Title
from app.schemas.title import TitleResponse

from app.services.tmdb_service import tmdb_service
from app.core.dependencies import get_current_user, require_role


router = APIRouter(
    prefix="/titles",
    tags=["Movies"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/", response_model=list[TitleResponse])
def get_all_titles(db: Session = Depends(get_db)):
    return db.query(Title).all()


@router.get("/{title_id}", response_model=TitleResponse)
def get_title(title_id: int, db: Session = Depends(get_db)):
    title = db.query(Title).filter(Title.id == title_id).first()
    if not title:
        raise HTTPException(status_code=404, detail="Title not found")
    return title


@router.post("/import/{tmdb_id}")
async def import_tmdb_movie(
    tmdb_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("admin")),
):
    try:
        movie_data = await tmdb_service.get_movie_details(tmdb_id)

        tmdb_id_value = movie_data.get("id")

        if not tmdb_id_value:
            raise HTTPException(
                status_code=404,
                detail="Movie not found on TMDB."
            )

        # Find existing movie or create a new one
        title = db.query(Title).filter(
            Title.tmdb_id == tmdb_id_value
        ).first()

        if not title:
            title = Title(
                name=movie_data.get("title") or "Untitled",
                duration_seconds=(movie_data.get("runtime") or 0) * 60,
                tmdb_id=tmdb_id_value
            )
            db.add(title)

        # Update movie information
        title.name = movie_data.get("title") or title.name
        title.description = movie_data.get("overview")
        title.duration_seconds = (movie_data.get("runtime") or 0) * 60
        title.tmdb_id = tmdb_id_value
        title.poster_path = movie_data.get("poster_path")
        title.backdrop_path = movie_data.get("backdrop_path")
        title.release_date = movie_data.get("release_date")
        title.vote_average = movie_data.get("vote_average")
        title.trailer_url = movie_data.get("trailer_url")

        genres = movie_data.get("genres", [])

        title.genre = ", ".join(
            genre.get("name", "") for genre in genres
        ) or None

        # Save movie before generating its timeline
        db.commit()
        db.refresh(title)

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        db.rollback()
        print("TMDB IMPORT ERROR:", repr(e))

        raise HTTPException(
            status_code=502,
            detail=f"Movie import failed: {type(e).__name__}: {str(e)}"
        )

    # Generate timeline for this movie
    # A timeline failure must not undo a successful movie import.
    

    return {
        "message": "Movie imported successfully.",
        "title_id": title.id,
        "tmdb_id": title.tmdb_id,
        "name": title.name,
        "poster_path": title.poster_path,
        "trailer_url": title.trailer_url,
        
    }
