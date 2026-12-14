from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any


class ToolError(RuntimeError):
    pass


def require_tool(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise ToolError(
            f"{name} was not found in PATH. Install ffmpeg (which provides "
            "ffmpeg and ffprobe), then run shorts-qc again."
        )
    return path


def run_command(args: list[str], timeout: float = 300) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            args,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        raise ToolError(f"Command timed out after {timeout:g} seconds: {args[0]}") from exc
    except OSError as exc:
        raise ToolError(f"Could not run {args[0]}: {exc}") from exc


@dataclass(frozen=True)
class MediaInfo:
    duration: float | None
    size_bytes: int | None
    format_name: str | None
    overall_bitrate: int | None
    video: dict[str, Any] | None
    audio: dict[str, Any] | None
    raw: dict[str, Any]


def _to_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _to_int(value: Any) -> int | None:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def parse_probe_json(data: dict[str, Any]) -> MediaInfo:
    streams = data.get("streams") or []
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    fmt = data.get("format") or {}
    duration = _to_float(fmt.get("duration"))
    if duration is None and video:
        duration = _to_float(video.get("duration"))
    return MediaInfo(
        duration=duration,
        size_bytes=_to_int(fmt.get("size")),
        format_name=fmt.get("format_name"),
        overall_bitrate=_to_int(fmt.get("bit_rate")),
        video=video,
        audio=audio,
        raw=data,
    )


def probe_media(path: Path, timeout: float = 60) -> MediaInfo:
    ffprobe = require_tool("ffprobe")
    result = run_command(
        [
            ffprobe,
            "-v", "error",
            "-show_format",
            "-show_streams",
            "-of", "json",
            str(path),
        ],
        timeout=timeout,
    )
    if result.returncode != 0:
        detail = result.stderr.strip().splitlines()[-1] if result.stderr.strip() else "unknown error"
        raise ToolError(f"ffprobe could not read the media file: {detail}")
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise ToolError("ffprobe returned invalid JSON") from exc
    return parse_probe_json(data)


def parse_frame_rate(stream: dict[str, Any] | None) -> float | None:
    if not stream:
        return None
    for key in ("avg_frame_rate", "r_frame_rate"):
        value = stream.get(key)
        if not value:
            continue
        try:
            rate = float(Fraction(str(value)))
        except (ValueError, ZeroDivisionError):
            rate = _to_float(value) or 0.0
        if rate > 0:
            return rate
    return None
