from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .probe import ToolError, require_tool, run_command


@dataclass(frozen=True)
class Segment:
    start: float
    end: float

    @property
    def duration(self) -> float:
        return max(0.0, self.end - self.start)


@dataclass(frozen=True)
class AudioAnalysis:
    integrated_lufs: float | None
    true_peak_dbtp: float | None
    silence_segments: list[Segment]


@dataclass(frozen=True)
class VideoAnalysis:
    black_segments: list[Segment]
    freeze_segments: list[Segment]


def parse_ebur128(stderr: str) -> tuple[float | None, float | None]:
    integrated_matches = re.findall(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", stderr)
    peak_matches = re.findall(r"Peak:\s*(-?\d+(?:\.\d+)?)\s*dBFS", stderr)
    integrated = float(integrated_matches[-1]) if integrated_matches else None
    peak = float(peak_matches[-1]) if peak_matches else None
    return integrated, peak


def parse_silence(stderr: str, media_duration: float | None = None) -> list[Segment]:
    events: list[tuple[str, float]] = []
    for kind, value in re.findall(
        r"silence_(start|end):\s*(-?\d+(?:\.\d+)?)", stderr
    ):
        events.append((kind, float(value)))
    segments: list[Segment] = []
    pending_start: float | None = None
    for kind, value in events:
        if kind == "start":
            pending_start = value
        elif pending_start is not None:
            segments.append(Segment(pending_start, value))
            pending_start = None
    if pending_start is not None and media_duration is not None:
        segments.append(Segment(pending_start, media_duration))
    return segments


def analyze_audio(
    path: Path, media_duration: float | None, timeout: float = 300
) -> AudioAnalysis:
    ffmpeg = require_tool("ffmpeg")
    result = run_command(
        [
            ffmpeg, "-hide_banner", "-nostats", "-i", str(path),
            "-map", "0:a:0", "-vn",
            "-af", "silencedetect=noise=-50dB:d=2,ebur128=peak=true",
            "-f", "null", "-",
        ],
        timeout=timeout,
    )
    if result.returncode != 0:
        detail = result.stderr.strip().splitlines()[-1] if result.stderr.strip() else "unknown error"
        raise ToolError(f"ffmpeg audio analysis failed: {detail}")
    integrated, peak = parse_ebur128(result.stderr)
    return AudioAnalysis(
        integrated_lufs=integrated,
        true_peak_dbtp=peak,
        silence_segments=parse_silence(result.stderr, media_duration),
    )


def parse_black_segments(stderr: str) -> list[Segment]:
    return [
        Segment(float(start), float(end))
        for start, end in re.findall(
            r"black_start:(\d+(?:\.\d+)?)\s+black_end:(\d+(?:\.\d+)?)", stderr
        )
    ]


def parse_freeze_segments(
    stderr: str, media_duration: float | None = None
) -> list[Segment]:
    starts = [float(v) for v in re.findall(r"freeze_start:\s*(\d+(?:\.\d+)?)", stderr)]
    ends = [float(v) for v in re.findall(r"freeze_end:\s*(\d+(?:\.\d+)?)", stderr)]
    segments: list[Segment] = []
    for index, start in enumerate(starts):
        if index < len(ends):
            end = ends[index]
        elif media_duration is not None:
            end = media_duration
        else:
            continue
        segments.append(Segment(start, end))
    return segments


def analyze_video_frames(
    path: Path, media_duration: float | None, timeout: float = 300
) -> VideoAnalysis:
    ffmpeg = require_tool("ffmpeg")
    result = run_command(
        [
            ffmpeg, "-hide_banner", "-nostats", "-i", str(path),
            "-map", "0:v:0", "-an",
            "-vf", "blackdetect=d=0.5:pix_th=0.10,freezedetect=n=-60dB:d=3",
            "-f", "null", "-",
        ],
        timeout=timeout,
    )
    if result.returncode != 0:
        detail = result.stderr.strip().splitlines()[-1] if result.stderr.strip() else "unknown error"
        raise ToolError(f"ffmpeg frame analysis failed: {detail}")
    return VideoAnalysis(
        black_segments=parse_black_segments(result.stderr),
        freeze_segments=parse_freeze_segments(result.stderr, media_duration),
    )
