
from typing import Any


class SubtitleLocalizationService:

    SUPPORTED_LANGUAGES = {
        "en": "English",
        "hi": "Hindi",
    }

    def validate_track_language(self, language: str) -> str:
        language = language.strip().lower()

        if language not in self.SUPPORTED_LANGUAGES:
            raise ValueError("Unsupported subtitle language.")

        return self.SUPPORTED_LANGUAGES[language]

    def build_localized_payload(
        self,
        original_text: str,
        localized_text: str,
        language: str,
        track_id: str,
        version: int = 1,
    ) -> dict[str, Any]:

        if language not in self.SUPPORTED_LANGUAGES:
            raise ValueError("Unsupported subtitle language.")

        if not original_text.strip() or not localized_text.strip():
            raise ValueError("Subtitle text cannot be empty.")

        if language == "en":
            raise ValueError(
                "Localized language must differ from original English."
            )

        return {
            "text": localized_text.strip(),
            "language": language,
            "language_name": self.SUPPORTED_LANGUAGES[language],
            "track_id": track_id,
            "version": version,
            "variant": "localized",
            "source_excerpt": original_text.strip(),
            "source_type": "localized_subtitle",
        }


subtitle_localization_service = SubtitleLocalizationService()
