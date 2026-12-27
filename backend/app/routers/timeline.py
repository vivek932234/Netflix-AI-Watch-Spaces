
import re
import yaml
from app.models.narrative_variation import NarrativeVariation, VariationOption

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    UploadFile,
    File,
    Form
)
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.title import Title
from app.models.timeline_event import TimelineEvent
from app.schemas.timeline_event import TimelineEventResponse

from app.services.trivia_service import get_trivia_for_timestamp
from app.services.subtitle_service import subtitle_service
from app.services.gemini_service import gemini_service
from app.models.subtitle_track import SubtitleTrack
from app.models.watch_space import WatchSpace

from pydantic import BaseModel, Field
from app.core.dependencies import get_current_user
from app.models.user import User
from app.services.subtitle_localization_service import (
    subtitle_localization_service
)
from app.core.dependencies import require_role

router = APIRouter(
    prefix="/titles",
    tags=["Timeline Events"]
)

def verify_title_host(
    title_id: int,
    current_user: User,
    db: Session
):
    watch_space = db.query(WatchSpace).filter(
        WatchSpace.title_id == title_id,
        WatchSpace.host_user_id == current_user.id
    ).first()

    if not watch_space:
        raise HTTPException(
            status_code=403,
            detail="Only the Watch Space host can upload subtitles."
        )

class LocalizedSubtitleRequest(BaseModel):
    original_text: str = Field(min_length=1)
    localized_text: str = Field(min_length=1)
    language: str
    track_id: str = Field(min_length=1)
    version: int = Field(default=1, ge=1)
    timestamp_seconds: int = Field(ge=0)
    trailer_id: str


class VariationCreateRequest(BaseModel):
    ts_seconds: int = Field(ge=0)
    label: str = Field(min_length=1, max_length=255)
    options: list[str] = Field(min_length=2, max_length=10)


@router.post("/{title_id}/variations")
def create_variation(
    title_id: int,
    request: VariationCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    title = db.query(Title).filter(Title.id == title_id).first()
    if not title:
        raise HTTPException(404, "Movie not found")

    clean_options = []
    seen = set()
    for option_label in request.options:
        clean_label = option_label.strip()
        if not clean_label:
            raise HTTPException(400, "Variation options cannot be empty")
        key = clean_label.casefold()
        if key in seen:
            raise HTTPException(400, "Variation options must be unique")
        seen.add(key)
        clean_options.append(clean_label)

    variation = NarrativeVariation(
        title_id=title_id,
        ts_seconds=request.ts_seconds,
        label=request.label.strip(),
        status="closed",
    )
    db.add(variation)
    db.flush()
    db.add_all([
        VariationOption(
            variation_id=variation.id,
            label=option_label,
            payload={"preauthored": True},
        )
        for option_label in clean_options
    ])
    db.commit()
    db.refresh(variation)
    return {
        "variation_id": variation.id,
        "title_id": title_id,
        "ts_seconds": variation.ts_seconds,
        "label": variation.label,
    }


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
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    title = db.query(Title).filter(
        Title.id == title_id
    ).first()

    if not title:
        raise HTTPException(404, "Movie not found")
    verify_title_host(title_id, current_user, db)

    if not title.trailer_url:
        raise HTTPException(400, "This movie does not have a trailer URL.")

    filename = (file.filename or "").lower()
    print("RECEIVED SUBTITLE FILENAME:", repr(file.filename))

    if not filename.endswith((".srt", ".vtt")):
        raise HTTPException(
            400,
            "Only SRT and VTT subtitle files are supported."
        )

    content = await file.read(2 * 1024 * 1024 + 1)

    if len(content) > 2 * 1024 * 1024:
        raise HTTPException(413, "Subtitle file must be smaller than 2 MB.")

    try:
        subtitle_text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(400, "Subtitle file must use UTF-8 encoding.")
    finally:
        await file.close()

    file_type = "vtt" if filename.endswith(".vtt") else "srt"

    segments = subtitle_service.parse_subtitle_text(
        subtitle_text,
        file_type
    )

    if not segments:
        raise HTTPException(400, "No valid timestamped subtitles were found.")

    trailer_match = re.search(
        r"(?:youtube\.com/embed/|youtu\.be/)([A-Za-z0-9_-]{11})",
        title.trailer_url
    )

    if not trailer_match:
        raise HTTPException(400, "Could not identify the YouTube trailer ID.")

    trailer_id = trailer_match.group(1)

    try:
        # Check whether subtitles were already uploaded for this trailer.
        existing = db.query(TimelineEvent).filter(
            TimelineEvent.title_id == title_id,
            TimelineEvent.event_type == "subtitle",
            TimelineEvent.payload["trailer_id"].astext == trailer_id
        ).first()

        if existing:
            return {
                "status": "already_exists",
                "message": "Subtitles have already been uploaded.",
                "events_created": 0
            }

        # Save every original subtitle segment.
        subtitle_events = []

        for segment in segments:
            subtitle_events.append(
                TimelineEvent(
                    title_id=title.id,
                    ts_seconds=int(segment["start_seconds"]),
                    event_type="subtitle",
                    payload={
                        "text": segment["text"],
                        "start_seconds": segment["start_seconds"],
                        "end_seconds": segment["end_seconds"],
                        "source_excerpt": segment["text"],
                        "source_type": "trailer_subtitle",
                        "trailer_id": trailer_id
                    }
                )
            )

        db.add_all(subtitle_events)
        db.flush()

        # Preserve the existing Gemini trivia generation.
        generated_events = []
        batch_size = 40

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
                        if int(segment["start_seconds"]) == timestamp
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

        db.add_all(generated_events)
        db.commit()

        return {
            "status": "success",
            "movie": title.name,
            "trailer_id": trailer_id,
            "subtitle_segments": len(segments),
            "subtitle_events_created": len(subtitle_events),
            "trivia_events_created": len(generated_events)
        }

    except Exception as error:
        db.rollback()
        print("TRAILER SUBTITLE UPLOAD ERROR:", repr(error))

        raise HTTPException(
            502,
            "Subtitle processing failed. Check backend logs."
        )

@router.post("/{title_id}/upload-localized-subtitles")
def upload_localized_subtitle(
    title_id: int,
    request: LocalizedSubtitleRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    title = db.query(Title).filter(
        Title.id == title_id
    ).first()

    if not title:
        raise HTTPException(404, "Movie not found")
    verify_title_host(title_id, current_user, db)

    try:
        payload = subtitle_localization_service.build_localized_payload(
            original_text=request.original_text,
            localized_text=request.localized_text,
            language=request.language,
            track_id=request.track_id,
            version=request.version
        )

        payload.update({
            "start_seconds": request.timestamp_seconds,
            "end_seconds": request.timestamp_seconds + 3,
            "trailer_id": request.trailer_id,
            "created_by": current_user.id
        })

        event = TimelineEvent(
            title_id=title_id,
            ts_seconds=request.timestamp_seconds,
            event_type="subtitle",
            payload=payload
        )

        db.add(event)
        db.commit()
        db.refresh(event)

        return {
            "status": "success",
            "message": "Localized subtitle saved successfully",
            "event_id": event.id,
            "payload": event.payload
        }

    except ValueError as error:
        db.rollback()
        raise HTTPException(400, str(error))

    except Exception as error:
        db.rollback()
        print("LOCALIZED SUBTITLE ERROR:", repr(error))
        raise HTTPException(500, "Could not save localized subtitle")


@router.post("/{title_id}/upload-subtitle-track")
async def upload_subtitle_track(
    title_id: int,
    file: UploadFile = File(...),
    language: str = Form(...),
    track_id: str = Form(...),
    version: int = Form(1, ge=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    title = db.query(Title).filter(
        Title.id == title_id
    ).first()

    if not title:
        raise HTTPException(404, "Movie not found")

    verify_title_host(title_id, current_user, db)


    if not title.trailer_url:
        raise HTTPException(400, "This movie has no trailer URL.")

    filename = (file.filename or "").lower()

    if not filename.endswith((".srt", ".vtt")):
        raise HTTPException(
            400,
            "Only SRT and VTT subtitle files are supported."
        )

    track_id = track_id.strip()

    if not track_id:
        raise HTTPException(
            400,
            "Track ID cannot be empty."
        )

    if len(track_id) > 100:
        raise HTTPException(
            400,
            "Track ID cannot exceed 100 characters."
        )

    if not re.fullmatch(r"[A-Za-z0-9_-]+", track_id):
        raise HTTPException(
            400,
            "Track ID can contain only letters, numbers, hyphens and underscores."
        )

    content = await file.read(2 * 1024 * 1024 + 1)

    if not content:
      await file.close()
      raise HTTPException(
        400,
        "Subtitle file cannot be empty."
    )

    if len(content) > 2 * 1024 * 1024:
      await file.close()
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

    try:
        language = language.strip().lower()

        language_name = (
            subtitle_localization_service
            .validate_track_language(language)
        )

        segments = subtitle_service.parse_subtitle_text(
            subtitle_text,
            file_type
        )

        if not segments:
            raise HTTPException(
                400,
                "No valid subtitle segments were found."
            )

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

        existing_track = db.query(SubtitleTrack).filter(
            SubtitleTrack.title_id == title_id,
            SubtitleTrack.trailer_id == trailer_id,
            SubtitleTrack.track_id == track_id.strip(),
            SubtitleTrack.version == version
        ).first()

        if existing_track:
            raise HTTPException(
                409,
                "This subtitle track version already exists."
            )

        track = SubtitleTrack(
            title_id=title_id,
            trailer_id=trailer_id,
            track_id=track_id.strip(),
            language=language,
            version=version,
            is_active=True,
            source_filename=file.filename
        )

        # Deactivate the previous versions of this track.
        previous_tracks = db.query(SubtitleTrack).filter(
            SubtitleTrack.title_id == title_id,
            SubtitleTrack.trailer_id == trailer_id,
            SubtitleTrack.track_id == track_id.strip(),
            SubtitleTrack.is_active.is_(True)
        ).all()

        for previous_track in previous_tracks:
            previous_track.is_active = False

        db.add(track)
        db.flush()

        subtitle_events = []

        variant = "original" if language == "en" else "localized"

        for segment in segments:
            payload = {
                "text": segment["text"],
                "language": language,
                "language_name": language_name,
                "track_id": track.track_id,
                "version": version,
                "variant": variant,
                "start_seconds": segment["start_seconds"],
                "end_seconds": segment["end_seconds"],
                "source_excerpt": segment["text"],
                "source_type": "subtitle_track",
                "trailer_id": trailer_id,
                "track_record_id": track.id
            }

            subtitle_events.append(
                TimelineEvent(
                    title_id=title_id,
                    ts_seconds=int(segment["start_seconds"]),
                    event_type="subtitle",
                    payload=payload
                )
            )

        db.add_all(subtitle_events)
        db.commit()
        db.refresh(track)

        return {
            "status": "success",
            "message": "Subtitle track uploaded successfully.",
            "track": {
                "id": track.id,
                "track_id": track.track_id,
                "language": track.language,
                "language_name": subtitle_localization_service.SUPPORTED_LANGUAGES.get(
    track.language,
    track.language
),
                "version": track.version,
                "is_active": track.is_active,
                "filename": track.source_filename
            },
            "subtitle_segments_created": len(subtitle_events)
        }

    except HTTPException:
        db.rollback()
        raise

    except ValueError as error:
        db.rollback()
        raise HTTPException(400, str(error))

    except Exception as error:
        db.rollback()
        print("SUBTITLE TRACK UPLOAD ERROR:", repr(error))
        raise HTTPException(
            500,
            "Could not upload subtitle track."
        )



@router.get("/{title_id}/subtitle-tracks")
def get_subtitle_tracks(
    title_id: int,
    db: Session = Depends(get_db)
):
    title = db.query(Title).filter(
        Title.id == title_id
    ).first()

    if not title:
        raise HTTPException(404, "Movie not found")

    tracks = db.query(SubtitleTrack).filter(
        SubtitleTrack.title_id == title_id
    ).order_by(
        SubtitleTrack.language.asc(),
        SubtitleTrack.version.desc()
    ).all()

    return {
        "title_id": title_id,
        "movie": title.name,
        "total_tracks": len(tracks),
        "tracks": [
            {
                "id": track.id,
                "track_id": track.track_id,
                "language": track.language,
                "language_name": subtitle_localization_service.SUPPORTED_LANGUAGES.get(
    track.language,
    track.language
),
                "version": track.version,
                "is_active": track.is_active,
                "filename": track.source_filename,
                "created_at": track.created_at
            }
            for track in tracks
        ]
    }


@router.post("/{title_id}/timeline/upload")
async def upload_title_timeline(
    title_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    title = db.query(Title).filter(Title.id == title_id).first()
    if not title:
        raise HTTPException(404, "Movie not found")

    filename = (file.filename or "").lower()
    if not filename.endswith((".json", ".yaml", ".yml")):
        raise HTTPException(400, "Timeline must be a JSON or YAML file")

    content = await file.read(5 * 1024 * 1024 + 1)
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(413, "Timeline file must be smaller than 5 MB")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(400, "Timeline file must use UTF-8 encoding")

    try:
        document = (
            yaml.safe_load(text)
            if filename.endswith((".yaml", ".yml"))
            else __import__("json").loads(text)
        )
    except Exception as error:
        raise HTTPException(400, f"Malformed timeline: {error}")

    events = document.get("events") if isinstance(document, dict) else None
    if not isinstance(events, list):
        raise HTTPException(400, "Timeline root must contain an 'events' array")

    allowed_types = {
        "scene",
        "character",
        "trivia",
        "glossary",
        "subtitle",
        "variation_point",
    }
    created = []
    seen_keys = set()
    for index, item in enumerate(events):
        if not isinstance(item, dict):
            raise HTTPException(400, f"Event {index + 1} must be an object")
        timestamp = item.get("ts")
        event_type = item.get("type")
        payload = item.get("payload")
        if (
            isinstance(timestamp, bool)
            or not isinstance(timestamp, (int, float))
            or timestamp < 0
        ):
            raise HTTPException(400, f"Event {index + 1} has an invalid ts")
        if event_type not in allowed_types:
            raise HTTPException(
                400,
                f"Event {index + 1} has unsupported type '{event_type}'",
            )
        if not isinstance(payload, dict):
            raise HTTPException(
                400,
                f"Event {index + 1} must contain an object payload",
            )
        key = (int(timestamp), event_type, __import__("json").dumps(payload, sort_keys=True))
        if key in seen_keys:
            raise HTTPException(
                400,
                f"Event {index + 1} duplicates another timeline event",
            )
        seen_keys.add(key)
        created.append(
            TimelineEvent(
                title_id=title_id,
                ts_seconds=int(timestamp),
                event_type=event_type,
                payload=payload,
            )
        )

    db.add_all(created)
    db.commit()
    return {
        "status": "success",
        "title_id": title_id,
        "events_created": len(created),
    }
