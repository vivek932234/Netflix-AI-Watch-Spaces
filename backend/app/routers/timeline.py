
import re

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    UploadFile,
    File
)
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.title import Title
from app.models.timeline_event import TimelineEvent
from app.schemas.timeline_event import TimelineEventResponse

from app.services.trivia_service import get_trivia_for_timestamp
from app.services.subtitle_service import subtitle_service
from app.services.gemini_service import gemini_service


router = APIRouter(
    prefix="/titles",
    tags=["Timeline Events"]
)


@router.get(
    "/{title_id}/timeline",
    response_model=list[TimelineEventResponse]
)
def get_title_timeline(
    title_id: int,
    start_seconds: int = Query(0, ge=0),
    end_seconds: int | None = Query(None, ge=0),
    db: Session = Depends(get_db)
):
    title = db.query(Title).filter(
        Title.id == title_id
    ).first()

    if not title:
        raise HTTPException(404, "Movie not found")

    if end_seconds is not None and end_seconds < start_seconds:
        raise HTTPException(
            400,
            "end_seconds must be greater than or equal to start_seconds"
        )

    query = db.query(TimelineEvent).filter(
        TimelineEvent.title_id == title_id,
        TimelineEvent.ts_seconds >= start_seconds
    )

    if end_seconds is not None:
        query = query.filter(
            TimelineEvent.ts_seconds <= end_seconds
        )

    return query.order_by(
        TimelineEvent.ts_seconds.asc()
    ).all()



@router.get("/{title_id}/trivia")
def get_title_trivia(
    title_id: int,
    current_seconds: int = Query(..., ge=0),
    db: Session = Depends(get_db)
):
    title = db.query(Title).filter(
        Title.id == title_id
    ).first()

    if not title:
        raise HTTPException(404, "Movie not found")

    if not title.trailer_url:
        return {"message": "No trailer available for this movie"}

    # Extract the current YouTube trailer ID
    trailer_match = re.search(
        r"(?:youtube\.com/embed/|youtu\.be/)([A-Za-z0-9_-]{11})",
        title.trailer_url
    )

    if not trailer_match:
        raise HTTPException(
            400,
            "Could not identify the YouTube trailer ID."
        )

    trailer_id = trailer_match.group(1)

    # Retrieve trivia only for this trailer
    trivia = get_trivia_for_timestamp(
        db=db,
        title_id=title_id,
        current_seconds=current_seconds,
        trailer_id=trailer_id
    )

    if not trivia:
        return {"message": "No trivia available at this timestamp"}

    return {
        "id": trivia.id,
        "title_id": trivia.title_id,
        "ts_seconds": trivia.ts_seconds,
        "event_type": trivia.event_type,
        "payload": trivia.payload
    }


@router.post("/{title_id}/upload-trailer-subtitles")
async def upload_trailer_subtitles(
    title_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    # 1. Verify movie
    title = db.query(Title).filter(
        Title.id == title_id
    ).first()

    if not title:
        raise HTTPException(404, "Movie not found")

    if not title.trailer_url:
        raise HTTPException(
            400,
            "This movie does not have a trailer URL."
        )

    # 2. Validate file extension
    filename = (file.filename or "").lower()

    if not filename.endswith((".srt", ".vtt")):
        raise HTTPException(
            400,
            "Only SRT and VTT subtitle files are supported."
        )

    # 3. Read subtitle file with a size limit
    content = await file.read(2 * 1024 * 1024 + 1)

    if len(content) > 2 * 1024 * 1024:
        raise HTTPException(
            413,
            "Subtitle file must be smaller than 2 MB."
        )

    try:
        subtitle_text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(
            400,
            "Subtitle file must use UTF-8 encoding."
        )
    finally:
        await file.close()

    file_type = "vtt" if filename.endswith(".vtt") else "srt"

    # 4. Parse timestamped subtitle segments
    segments = subtitle_service.parse_subtitle_text(
        subtitle_text,
        file_type
    )

    if not segments:
        raise HTTPException(
            400,
            "No valid timestamped subtitles were found."
        )

    # 5. Extract the YouTube trailer ID
    trailer_match = re.search(
        r"(?:youtube\.com/embed/|youtu\.be/)([A-Za-z0-9_-]{11})",
        title.trailer_url
    )

    if not trailer_match:
        raise HTTPException(
            400,
            "Could not identify a YouTube trailer ID."
        )

    trailer_id = trailer_match.group(1)

    # 6. Avoid duplicate upload processing
    existing = db.query(TimelineEvent).filter(
        TimelineEvent.title_id == title_id,
        TimelineEvent.event_type == "trivia",
        TimelineEvent.payload["source_type"].astext == "trailer_subtitle",
        TimelineEvent.payload["trailer_id"].astext == trailer_id
    ).first()

    if existing:
        return {
            "status": "already_exists",
            "message": "Trailer trivia has already been generated.",
            "events_created": 0
        }

    # 7. Generate trivia using Gemini
    generated_events = []
    batch_size = 40

    try:
        for index in range(0, len(segments), batch_size):
            batch = segments[index:index + batch_size]

            trivia_items = await gemini_service.generate_trivia(
                movie_title=title.name,
                subtitle_segments=batch
            )

            for item in trivia_items:
                timestamp = item["timestamp_seconds"]
                excerpt = item["source_excerpt"]

                matching_segment = next(
                    (
                        segment for segment in batch
                        if segment["start_seconds"] == timestamp
                        and excerpt.casefold() in segment["text"].casefold()
                    ),
                    None
                )

                if not matching_segment:
                    continue

                generated_events.append(
                    TimelineEvent(
                        title_id=title.id,
                        ts_seconds=timestamp,
                        event_type="trivia",
                        payload={
                            "text": item["text"],
                            "source_excerpt": excerpt,
                            "source_type": "trailer_subtitle",
                            "trailer_id": trailer_id
                        }
                    )
                )

        if not generated_events:
            return {
                "status": "no_trivia_generated",
                "events_created": 0
            }

        db.add_all(generated_events)
        db.commit()

        return {
            "status": "success",
            "movie": title.name,
            "trailer_id": trailer_id,
            "subtitle_segments": len(segments),
            "events_created": len(generated_events)
        }

    except Exception as error:
        db.rollback()
        print("TRAILER TRIVIA ERROR:", repr(error))

        raise HTTPException(
            502,
            "Trailer trivia generation failed. Check backend logs."
        )
