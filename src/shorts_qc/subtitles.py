from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Cue:
    start: float
    end: float
    text: str


class SubtitleError(ValueError):
    pass


_ASS_TAG = re.compile(r"\{[^}]*\}")
_SRT_TIME = re.compile(
    r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})\s*-->\s*"
    r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})"
)


def _ass_time(value: str) -> float:
    match = re.fullmatch(r"(\d+):(\d{2}):(\d{2})\.(\d{1,3})", value.strip())
    if not match:
        raise SubtitleError(f"Invalid ASS timestamp: {value!r}")
    hours, minutes, seconds, fraction = match.groups()
    return (
        int(hours) * 3600
        + int(minutes) * 60
        + int(seconds)
        + int(fraction.ljust(3, "0")) / 1000
    )


def parse_ass(text: str) -> list[Cue]:
    cues: list[Cue] = []
    fields: list[str] | None = None
    in_events = False
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line.lower() == "[events]":
            in_events = True
            continue
        if line.startswith("[") and line.endswith("]"):
            in_events = False
            continue
        if not in_events:
            continue
        if line.lower().startswith("format:"):
            fields = [part.strip().lower() for part in line.split(":", 1)[1].split(",")]
            continue
        if not line.lower().startswith("dialogue:"):
            continue
        if fields is None:
            fields = [
                "layer", "start", "end", "style", "name", "marginl",
                "marginr", "marginv", "effect", "text",
            ]
        payload = line.split(":", 1)[1].lstrip()
        parts = payload.split(",", len(fields) - 1)
        if len(parts) != len(fields):
            raise SubtitleError(f"Malformed ASS Dialogue line: {raw_line!r}")
        row = dict(zip(fields, parts, strict=True))
        try:
            start = _ass_time(row["start"])
            end = _ass_time(row["end"])
        except KeyError as exc:
            raise SubtitleError("ASS Events format must include Start, End and Text") from exc
        cue_text = _ASS_TAG.sub("", row.get("text", ""))
        cue_text = cue_text.replace(r"\N", "\n").replace(r"\n", "\n").strip()
        cues.append(Cue(start, end, cue_text))
    return cues


def parse_srt(text: str) -> list[Cue]:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        return []
    cues: list[Cue] = []
    for block in re.split(r"\n\s*\n", normalized):
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        time_index = next(
            (index for index, line in enumerate(lines) if "-->" in line), None
        )
        if time_index is None:
            raise SubtitleError(f"Malformed SRT block: {block[:80]!r}")
        match = _SRT_TIME.search(lines[time_index])
        if not match:
            raise SubtitleError(f"Invalid SRT timestamp line: {lines[time_index]!r}")
        values = [int(value) for value in match.groups()]

        def convert(offset: int) -> float:
            hours, minutes, seconds, millis = values[offset : offset + 4]
            return hours * 3600 + minutes * 60 + seconds + millis / 1000

        cue_text = "\n".join(lines[time_index + 1 :]).strip()
        cue_text = re.sub(r"<[^>]+>", "", cue_text).strip()
        cues.append(Cue(convert(0), convert(4), cue_text))
    return cues


def load_subtitles(path: Path) -> list[Cue]:
    suffix = path.suffix.lower()
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    if suffix == ".ass":
        return parse_ass(text)
    if suffix == ".srt":
        return parse_srt(text)
    raise SubtitleError("Subtitle file must use .ass or .srt")
