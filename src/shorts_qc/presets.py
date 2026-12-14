from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Preset:
    name: str
    vertical: bool
    max_duration_seconds: float | None
    min_width: int
    min_height: int
    target_loudness_lufs: float = -14.0
    max_true_peak_dbtp: float = -1.0


# These are practical publishing recommendations, not guarantees about any
# platform's current acceptance rules. Platforms change limits and processing.
PRESETS: dict[str, Preset] = {
    "youtube-shorts": Preset("youtube-shorts", True, 180.0, 720, 1280),
    "douyin": Preset("douyin", True, 600.0, 720, 1280),
    "tiktok": Preset("tiktok", True, 600.0, 720, 1280),
    "generic": Preset("generic", False, None, 0, 0),
}
