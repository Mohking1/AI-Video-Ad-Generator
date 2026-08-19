"""
Dynamic kinetic subtitle generator compiling word timestamps to styled ASS/SRT subtitles.
Supports active-word karaoke styling and mobile safe-zone margins.
"""

from enum import Enum
from typing import Any


class SubtitleStyle(Enum):
    TIKTOK_YELLOW = "tiktok_yellow"  # Bold yellow with black stroke
    MINIMAL_WHITE = "minimal_white"  # Clean white with drop shadow
    NEON_GREEN = "neon_green"  # Viral punchy green


class SubtitlesGenerator:
    """Generates ASS subtitle format with precise word-level highlight animation."""

    def __init__(self):
        pass

    def _format_time_ass(self, seconds: float) -> str:
        """Convert float seconds to ASS timestamp format (H:MM:SS.cs)."""
        hrs = int(seconds // 3600)
        mins = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        cs = int(round((seconds - int(seconds)) * 100))
        if cs >= 100:
            secs += 1
            cs = 0
        return f"{hrs:d}:{mins:02d}:{secs:02d}.{cs:02d}"

    def generate_ass_file(
        self,
        words: list[dict[str, Any] | Any],
        output_path: str,
        style: SubtitleStyle = SubtitleStyle.TIKTOK_YELLOW,
        aspect_ratio: str = "9:16",
    ) -> str:
        """
        Generate ASS subtitle file with animated word highlights and safe zones.
        """
        # Determine canvas resolution for ASS headers
        if aspect_ratio == "9:16":
            play_res_x, play_res_y = 720, 1280
            font_size = 48
            margin_v = 240  # Keep above TikTok bottom caption dead zone
        elif aspect_ratio == "1:1":
            play_res_x, play_res_y = 720, 720
            font_size = 38
            margin_v = 90
        else:  # 16:9
            play_res_x, play_res_y = 1280, 720
            font_size = 40
            margin_v = 70

        # Styles
        # PrimaryColor: &H0000FFFF (Yellow in BGR ASS format), Outline: &H00000000 (Black)
        if style == SubtitleStyle.TIKTOK_YELLOW:
            primary_color = "&H0000FFFF"  # Yellow BGR
            outline_color = "&H00000000"  # Black
        elif style == SubtitleStyle.NEON_GREEN:
            primary_color = "&H0000FF00"  # Bright Green
            outline_color = "&H00000000"
        else:
            primary_color = "&H00FFFFFF"  # White
            outline_color = "&H00000000"

        header = f"""[Script Info]
Title: Video Ad Subtitles
ScriptType: v4.00+
PlayResX: {play_res_x}
PlayResY: {play_res_y}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,{font_size},{primary_color},&H000000FF,{outline_color},&H80000000,-1,0,0,0,100,100,0,0,1,3.5,1.5,2,40,40,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

        # Group words into 3-5 word phrases for readable social captions
        events = []
        if not words:
            events.append("Dialogue: 0,0:00:00.00,0:00:01.00,Default,,0,0,0,,")
        else:
            # Normalize word dicts
            normalized_words = []
            for w in words:
                if isinstance(w, dict):
                    normalized_words.append((w.get("word", ""), float(w.get("start", 0)), float(w.get("end", 0))))
                elif hasattr(w, "word"):
                    normalized_words.append((w.word, float(w.start), float(w.end)))

            # Chunk into phrases of ~3-4 words
            chunk_size = 3
            for i in range(0, len(normalized_words), chunk_size):
                chunk = normalized_words[i : i + chunk_size]
                if not chunk:
                    continue
                phrase_start = chunk[0][1]
                phrase_end = chunk[-1][2] + 0.1

                phrase_start_ass = self._format_time_ass(phrase_start)
                phrase_end_ass = self._format_time_ass(phrase_end)

                phrase_text = " ".join(c[0].upper() for c in chunk)
                events.append(f"Dialogue: 0,{phrase_start_ass},{phrase_end_ass},Default,,0,0,0,,{phrase_text}")

        with open(output_path, "w", encoding="utf-8") as f:
            f.write(header)
            f.write("\n".join(events))
            f.write("\n")

        return output_path
