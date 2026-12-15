
import re


class SubtitleService:

    def parse_subtitle_text(self, subtitle_text: str, file_type: str):
        """Parse SRT or VTT into timestamped subtitle segments."""

        segments = []

        subtitle_text = subtitle_text.lstrip("\ufeff")
        blocks = re.split(r"\n\s*\n", subtitle_text.strip())

        timestamp_pattern = re.compile(
            r"(\d{2,}):(\d{2}):(\d{2})[,.](\d{3})"
            r"\s*-->\s*"
            r"(\d{2,}):(\d{2}):(\d{2})[,.](\d{3})"
        )

        short_timestamp_pattern = re.compile(
            r"(\d{1,2}):(\d{2})[,.](\d{3})"
            r"\s*-->\s*"
            r"(\d{1,2}):(\d{2})[,.](\d{3})"
        )

        for block in blocks:

            if block.startswith(("WEBVTT", "NOTE", "STYLE", "REGION")):
                continue

            match = timestamp_pattern.search(block)

            if match:
                values = [int(value) for value in match.groups()]

                start_seconds = (
                    values[0] * 3600
                    + values[1] * 60
                    + values[2]
                    + values[3] / 1000
                )

                end_seconds = (
                    values[4] * 3600
                    + values[5] * 60
                    + values[6]
                    + values[7] / 1000
                )

                content = block[match.end():]

            elif file_type == "vtt":
                match = short_timestamp_pattern.search(block)

                if not match:
                    continue

                values = [int(value) for value in match.groups()]

                start_seconds = (
                    values[0] * 60
                    + values[1]
                    + values[2] / 1000
                )

                end_seconds = (
                    values[3] * 60
                    + values[4]
                    + values[5] / 1000
                )

                content = block[match.end():]

            else:
                continue

            lines = []

            for line in content.splitlines():
                line = re.sub(r"<[^>]+>", "", line).strip()
                line = re.sub(r"\{[^}]*\}", "", line)

                if line and not line.isdigit():
                    lines.append(line)

            text = " ".join(lines).strip()

            if text:
                segments.append({
                    "start_seconds": start_seconds,
                    "end_seconds": end_seconds,
                    "text": text
                })

        return segments


subtitle_service = SubtitleService()
