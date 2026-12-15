
import json
import httpx
import asyncio
from app.core.config import settings


class GeminiService:

    def __init__(self):
        self.api_key = settings.GEMINI_API_KEY
        self.model = settings.GEMINI_MODEL

    async def generate_trivia(
        self,
        movie_title: str,
        subtitle_segments: list
    ):
        if not self.api_key:
            raise ValueError("Gemini API key is not configured.")

        if not subtitle_segments:
            return []

        allowed_timestamps = [
            segment["start_seconds"]
            for segment in subtitle_segments
        ]

        prompt = f"""
You are a movie knowledge assistant.

Movie: {movie_title}

Analyze the following timestamped subtitle segments.

SUBTITLES:
{json.dumps(subtitle_segments, ensure_ascii=False)}

Generate up to 5 short, interesting trivia or context cards.

STRICT RULES:
1. Use only information supported by the supplied subtitles.
2. Do not invent movie facts, scenes, characters or events.
3. Use only timestamps present in the supplied subtitle segments.
4. Each timestamp_seconds must exactly match one supplied start_seconds.
5. If there is insufficient information, return fewer cards.
6. Do not generate generic facts unrelated to the subtitles.

Return valid JSON in this exact structure:

{{
    "trivia": [
        {{
            "timestamp_seconds": 10,
            "text": "A short contextual explanation.",
            "source_excerpt": "The supporting subtitle text."
        }}
    ]
}}

Return an empty trivia array if no useful trivia can be supported.
"""

        url = (
            f"https://generativelanguage.googleapis.com/"
            f"v1beta/models/{self.model}:generateContent"
        )

        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt}
                    ]
                }
            ],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.2
            }
        }

        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
    url,
    headers={
        "x-goog-api-key": self.api_key,
        "Content-Type": "application/json"
    },
    json=payload
)

            response.raise_for_status()
            result = response.json()

        generated_text = (
            result["candidates"][0]["content"]["parts"][0]["text"]
        )

        parsed_result = json.loads(generated_text)

        valid_timestamps = set(allowed_timestamps)
        validated_trivia = []

        for item in parsed_result.get("trivia", []):
            timestamp = item.get("timestamp_seconds")
            text = item.get("text")
            excerpt = item.get("source_excerpt")

            if (
                timestamp in valid_timestamps
                and isinstance(text, str)
                and text.strip()
                and isinstance(excerpt, str)
                and excerpt.strip()
            ):
                validated_trivia.append({
                    "timestamp_seconds": timestamp,
                    "text": text.strip(),
                    "source_excerpt": excerpt.strip()
                })

        return validated_trivia



    async def generate_qa_answer(self, prompt: str):
        if not self.api_key:
            raise ValueError("Gemini API key is not configured.")

        url = (
            f"https://generativelanguage.googleapis.com/"
            f"v1beta/models/{self.model}:generateContent"
        )

        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt}
                    ]
                }
            ],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.1
            }
        }

        retryable_statuses = {429, 500, 502, 503, 504}

        async with httpx.AsyncClient(timeout=90.0) as client:
            for attempt in range(3):
                try:
                    response = await client.post(
                        url,
                        headers={
                            "x-goog-api-key": self.api_key,
                            "Content-Type": "application/json"
                        },
                        json=payload
                    )

                    if response.status_code in retryable_statuses:
                        response.raise_for_status()

                    response.raise_for_status()

                    result = response.json()

                    generated_text = (
                        result["candidates"][0]
                        ["content"]["parts"][0]["text"]
                    )

                    return json.loads(generated_text)

                except httpx.HTTPStatusError as error:
                    if (
                        error.response.status_code not in retryable_statuses
                        or attempt == 2
                    ):
                        raise

                    await asyncio.sleep(2 ** (attempt + 1))

                except (httpx.TimeoutException, httpx.TransportError):
                    if attempt == 2:
                        raise

                    await asyncio.sleep(2 ** (attempt + 1))



gemini_service = GeminiService()
