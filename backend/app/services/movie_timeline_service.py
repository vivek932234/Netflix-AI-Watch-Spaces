
from sqlalchemy.orm import Session

from app.models.timeline_event import TimelineEvent
from app.models.title import Title

from app.services.subtitle_service import subtitle_service
from app.services.gemini_service import gemini_service


class MovieTimelineService:

    async def generate_and_store(self, db: Session, title: Title):
        # Avoid regenerating an existing timeline
        existing_events = db.query(TimelineEvent).filter(
            TimelineEvent.title_id == title.id,
            TimelineEvent.event_type == "trivia"
        ).count()

        if existing_events:
            return {
                "status": "already_exists",
                "events_created": 0
            }

        # Extract release year
        release_year = None

        if title.release_date:
            try:
                release_year = int(str(title.release_date)[:4])
            except (ValueError, TypeError):
                pass

        # Retrieve subtitles
        subtitles = await subtitle_service.get_movie_subtitles(
            movie_title=title.name,
            release_year=release_year
        )

        if not subtitles:
            return {
                "status": "no_subtitles",
                "events_created": 0
            }

        # Process subtitles in manageable batches
        batch_size = 40
        generated_events = []

        for index in range(0, len(subtitles), batch_size):
            batch = subtitles[index:index + batch_size]

            trivia_items = await gemini_service.generate_trivia(
                movie_title=title.name,
                subtitle_segments=batch
            )

            for item in trivia_items:
                timestamp = item["timestamp_seconds"]
                excerpt = item["source_excerpt"]

                # Verify that the cited excerpt exists in the source batch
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
                            "source_excerpt": excerpt
                        }
                    )
                )

        if not generated_events:
            return {
                "status": "no_trivia_generated",
                "events_created": 0
            }

        try:
            db.add_all(generated_events)
            db.commit()

            return {
                "status": "success",
                "events_created": len(generated_events)
            }

        except Exception:
            db.rollback()
            raise


movie_timeline_service = MovieTimelineService()
