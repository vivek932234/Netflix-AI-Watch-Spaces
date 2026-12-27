from app.database.connection import SessionLocal
from app.models.narrative_variation import (
    NarrativeVariation,
    VariationOption,
)
from app.models.title import Title
from app.models.timeline_event import TimelineEvent


DEMO_TITLE_NAME = "Demo Sample Film (PRD fixture)"

DEMO_EVENTS = [
    {
        "ts": 12,
        "type": "scene",
        "payload": {"text": "Mara arrives at the observatory before dawn."},
    },
    {
        "ts": 28,
        "type": "character",
        "payload": {"text": "Mara is introduced as the observatory engineer."},
    },
    {
        "ts": 45,
        "type": "trivia",
        "payload": {
            "text": "The brass instrument in the scene is a model of a historic astrolabe.",
            "source_excerpt": "Mara carefully turns the brass instrument toward the window.",
        },
    },
    {
        "ts": 64,
        "type": "glossary",
        "payload": {
            "term": "zenith",
            "definition": "The point in the sky directly above an observer.",
        },
    },
    {
        "ts": 88,
        "type": "subtitle",
        "payload": {
            "text": "The signal returns every seven minutes.",
            "source_excerpt": "The signal returns every seven minutes.",
            "language": "en",
        },
    },
    {
        "ts": 120,
        "type": "variation_point",
        "payload": {
            "text": "Mara chooses how to answer the radio transmission.",
            "options": [
                {"id": "reassure", "label": "Tell them the station is safe."},
                {"id": "warn", "label": "Warn them to stay away."},
            ],
        },
    },
    {
        "ts": 151,
        "type": "trivia",
        "payload": {
            "text": "The repeating seven-minute signal is the clue Mara follows.",
            "source_excerpt": "Seven minutes. It has been repeating all night.",
        },
    },
    {
        "ts": 210,
        "type": "scene",
        "payload": {"text": "Mara records the final transmission in her logbook."},
    },
]


def seed_demo():
    db = SessionLocal()
    try:
        title = db.query(Title).filter(
            Title.name == DEMO_TITLE_NAME
        ).first()
        if title is None:
            title = Title(
                name=DEMO_TITLE_NAME,
                description="A small authored timeline fixture for local testing.",
                duration_seconds=300,
                genre="Drama, Mystery",
            )
            db.add(title)
            db.flush()

        existing_events = db.query(TimelineEvent).filter(
            TimelineEvent.title_id == title.id
        ).count()
        if existing_events == 0:
            db.add_all(
                [
                    TimelineEvent(
                        title_id=title.id,
                        ts_seconds=event["ts"],
                        event_type=event["type"],
                        payload=event["payload"],
                    )
                    for event in DEMO_EVENTS
                ]
            )

        variation = db.query(NarrativeVariation).filter(
            NarrativeVariation.title_id == title.id,
            NarrativeVariation.ts_seconds == 120,
        ).first()
        if variation is None:
            variation = NarrativeVariation(
                title_id=title.id,
                ts_seconds=120,
                label="Mara's response",
                status="closed",
            )
            db.add(variation)
            db.flush()
            db.add_all(
                [
                    VariationOption(
                        variation_id=variation.id,
                        label="Tell them the station is safe.",
                        payload={"preauthored": True, "option_key": "reassure"},
                    ),
                    VariationOption(
                        variation_id=variation.id,
                        label="Warn them to stay away.",
                        payload={"preauthored": True, "option_key": "warn"},
                    ),
                ]
            )

        db.commit()
        return title.id
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    title_id = seed_demo()
    print(f"Demo title is ready (id={title_id}); no existing data was deleted.")
