
import json

from app.services.gemini_service import gemini_service


async def answer_movie_question(
    movie_title: str,
    current_seconds: int,
    question: str,
    timeline_events: list
):
    """
    Generate an answer using only timeline events
    available up to the current playback timestamp.
    """

    if not timeline_events:
        return {
            "answer": (
                "I don't have enough information in the available "
                "movie timeline to answer that question."
            ),
            "source_events": []
        }

    context = []

    for event in timeline_events:
        payload = event.payload or {}

        context.append({
            "event_id": event.id,
            "timestamp_seconds": event.ts_seconds,
            "event_type": event.event_type,
            "information": payload.get("text", ""),
            "source_excerpt": payload.get("source_excerpt", ""),
            "metadata": payload,
        })

    prompt = f"""
You are a movie assistant for a synchronized movie-watching platform.

Movie: {movie_title}
Current playback timestamp: {current_seconds} seconds

USER QUESTION:
{question}

AVAILABLE TIMELINE INFORMATION:
{json.dumps(context, ensure_ascii=False)}

STRICT RULES:
1. Answer only using the available timeline information.
2. Do not use outside movie knowledge.
3. Never invent characters, events, dialogue, or explanations.
4. Do not reveal information from events after the current timestamp.
5. If the information does not support an answer, clearly say:
   "I don't have enough information in the available movie timeline."
6. Include the IDs of the timeline events that directly support your answer.
7. Keep the answer concise and relevant.

Return valid JSON in this exact structure:

{{
    "answer": "Your grounded answer",
    "source_event_ids": [1, 2]
}}

If there is insufficient information, return an empty source_event_ids array.
"""

    result = await gemini_service.generate_qa_answer(prompt)

    allowed_ids = {
        event.id for event in timeline_events
    }

    valid_ids = [
        event_id
        for event_id in result.get("source_event_ids", [])
        if event_id in allowed_ids
    ]

    answer = result.get("answer", "").strip()

    if not answer or not valid_ids:
        return {
            "answer": (
                "I don't have enough information in the available "
                "movie timeline to answer that question."
            ),
            "source_events": []
        }

    source_events = [
        item for item in context
        if item["event_id"] in valid_ids
    ]

    # Prefer original subtitles over duplicate trivia evidence.
    unique_sources = {}

    for item in source_events:
        key = (
            item["timestamp_seconds"],
            item["source_excerpt"].strip().casefold()
            or item["information"].strip().casefold()
            or json.dumps(item["metadata"], sort_keys=True).casefold()
        )

        existing = unique_sources.get(key)

        if existing is None or (
            item["event_type"] == "subtitle"
            and existing["event_type"] != "subtitle"
        ):
            unique_sources[key] = item

    source_events = list(unique_sources.values())

    return {
        "answer": answer,
        "source_events": source_events
    }
