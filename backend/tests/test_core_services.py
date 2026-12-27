from app.services.subtitle_service import subtitle_service
from app.services.websocket_manager import ConnectionManager
from app.services.recommendation_service import generate_recommendations
from app.services.ai_qa_service import answer_movie_question
import asyncio


def test_srt_parser():
    srt = (
        "1\n"
        "00:00:01,000 --> 00:00:03,500\n"
        "Hello there\n\n"
        "2\n"
        "00:00:05,000 --> 00:00:07,000\n"
        "Goodbye\n"
    )
    segments = subtitle_service.parse_subtitle_text(srt, "srt")
    assert len(segments) == 2
    assert segments[0]["start_seconds"] == 1.0
    assert segments[0]["text"] == "Hello there"


def test_vtt_parser():
    vtt = (
        "WEBVTT\n\n"
        "00:01.000 --> 00:03.000\n"
        "A VTT line\n"
    )
    segments = subtitle_service.parse_subtitle_text(vtt, "vtt")
    assert len(segments) == 1
    assert segments[0]["start_seconds"] == 1.0


def test_connection_manager_initial_and_drift_state():
    manager = ConnectionManager()
    state = manager.get_playback_state(42)
    assert state["status"] == "paused"
    assert state["position"] == 0.0

    updated = manager.update_playback_state(
        42,
        "playing",
        12.5,
        7,
    )
    assert updated["status"] == "playing"
    assert updated["position"] == 12.5


def test_connection_manager_extrapolates_playing_position(monkeypatch):
    from app.services import websocket_manager

    manager = ConnectionManager()
    manager.update_playback_state(42, "playing", 12.5, 7)
    manager.playback_states[42]["updated_at"] = 100.0
    monkeypatch.setattr(websocket_manager.time, "time", lambda: 102.0)

    state = manager.get_playback_state(42)

    assert state["position"] == 14.5
    assert manager.playback_states[42]["position"] == 12.5


def test_recommendation_cold_start(db):
    recommendations = generate_recommendations(db, 999999)
    assert isinstance(recommendations, list)


def test_grounded_ai_answer_accepts_only_retrieved_event_ids(monkeypatch):
    class Event:
        def __init__(self, event_id, ts, text):
            self.id = event_id
            self.ts_seconds = ts
            self.event_type = "subtitle"
            self.payload = {
                "text": text,
                "source_excerpt": text,
            }

    from app.services import gemini_service as gemini_module

    async def generate(prompt):
        return {
            "answer": "The character entered at 10 seconds.",
            "source_event_ids": [1, 999],
        }

    monkeypatch.setattr(
        gemini_module.gemini_service,
        "generate_qa_answer",
        generate,
    )

    result = asyncio.run(
        answer_movie_question(
            movie_title="Test Movie",
            current_seconds=20,
            question="Who entered?",
            timeline_events=[Event(1, 10, "A character entered.")],
        )
    )
    assert result["answer"]
    assert [source["event_id"] for source in result["source_events"]] == [1]


def test_grounded_ai_answer_includes_structured_timeline_metadata(monkeypatch):
    class GlossaryEvent:
        id = 7
        ts_seconds = 12
        event_type = "glossary"
        payload = {
            "term": "concourse",
            "definition": "A public hall in a station.",
        }

    prompts = []

    from app.services import gemini_service as gemini_module

    async def generate(prompt):
        prompts.append(prompt)
        return {
            "answer": "A public hall in a station.",
            "source_event_ids": [7],
        }

    monkeypatch.setattr(
        gemini_module.gemini_service,
        "generate_qa_answer",
        generate,
    )
    result = asyncio.run(
        answer_movie_question(
            movie_title="Test Movie",
            current_seconds=20,
            question="What is a concourse?",
            timeline_events=[GlossaryEvent()],
        )
    )
    assert "A public hall in a station." in prompts[0]
    assert result["source_events"][0]["metadata"]["term"] == "concourse"


def test_grounded_ai_answer_declines_missing_context():
    result = asyncio.run(
        answer_movie_question(
            movie_title="Test Movie",
            current_seconds=20,
            question="Who is in the next scene?",
            timeline_events=[],
        )
    )
    assert "don't have enough information" in result["answer"]
    assert result["source_events"] == []
