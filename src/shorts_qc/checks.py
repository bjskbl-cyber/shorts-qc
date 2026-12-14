from __future__ import annotations

import os
import re
from pathlib import Path

from .analysis import AudioAnalysis, Segment, VideoAnalysis
from .models import CheckResult, Report, Status
from .presets import Preset
from .probe import MediaInfo, parse_frame_rate
from .subtitles import Cue, SubtitleError, load_subtitles


def _result(
    category: str,
    name: str,
    status: Status,
    measured: str,
    recommendation: str = "",
) -> CheckResult:
    return CheckResult(category, name, status, measured, recommendation)


def _fmt_seconds(value: float | None) -> str:
    return "unknown" if value is None else f"{value:.3f} s"


def _segment_summary(segments: list[Segment]) -> str:
    if not segments:
        return "none detected"
    longest = max(segments, key=lambda segment: segment.duration)
    return (
        f"{len(segments)} segment(s); longest {longest.duration:.2f} s "
        f"({longest.start:.2f}–{longest.end:.2f} s)"
    )


def check_file(path: Path) -> list[CheckResult]:
    if not path.exists():
        return [
            _result(
                "file", "exists", Status.FAIL, f"{path} does not exist",
                "Check the path and try again.",
            )
        ]
    if not path.is_file():
        return [
            _result(
                "file", "exists", Status.FAIL, f"{path} is not a regular file",
                "Pass a video file, not a directory or special file.",
            )
        ]
    readable = os.access(path, os.R_OK)
    size = path.stat().st_size
    return [
        _result(
            "file", "readable", Status.PASS if readable and size > 0 else Status.FAIL,
            f"{size:,} bytes; readable={readable}",
            "" if readable and size > 0 else "The file is empty or cannot be read.",
        )
    ]


def check_media(
    info: MediaInfo,
    preset: Preset,
    max_duration: float | None,
) -> list[CheckResult]:
    checks: list[CheckResult] = []
    duration = info.duration
    limit = preset.max_duration_seconds if max_duration is None else max_duration
    if duration is None:
        checks.append(
            _result("video", "duration", Status.FAIL, "unknown",
                    "ffprobe could not determine the duration; re-export the file.")
        )
    elif limit is not None and duration > limit:
        checks.append(
            _result(
                "video", "duration", Status.FAIL,
                f"{duration:.3f} s (preset recommendation ≤ {limit:g} s)",
                "Trim the video or choose a preset / --max-duration that fits.",
            )
        )
    else:
        checks.append(
            _result("video", "duration", Status.PASS, _fmt_seconds(duration))
        )

    video = info.video
    if not video:
        checks.append(
            _result("video", "video stream", Status.FAIL, "none",
                    "Export a file containing a video stream.")
        )
    else:
        width = int(video.get("width") or 0)
        height = int(video.get("height") or 0)
        if width <= 0 or height <= 0:
            checks.append(
                _result("video", "resolution", Status.FAIL, f"{width}×{height}",
                        "Re-export with a valid resolution.")
            )
        else:
            ratio = width / height
            if preset.vertical:
                ratio_ok = abs(ratio - 9 / 16) <= 0.01
                size_ok = width >= preset.min_width and height >= preset.min_height
                status = Status.PASS if ratio_ok and size_ok else Status.WARN
                recommendation = ""
                if not ratio_ok:
                    recommendation = "Use a 9:16 canvas for this preset."
                elif not size_ok:
                    recommendation = "Prefer 720×1280 or 1080×1920 for sharper playback."
                checks.append(
                    _result(
                        "video", "resolution / aspect ratio", status,
                        f"{width}×{height}; ratio {ratio:.4f}", recommendation,
                    )
                )
            else:
                checks.append(
                    _result(
                        "video", "resolution / aspect ratio", Status.PASS,
                        f"{width}×{height}; ratio {ratio:.4f}",
                    )
                )

        codec = str(video.get("codec_name") or "unknown").lower()
        if codec == "h264":
            checks.append(_result("video", "codec", Status.PASS, codec))
        elif codec in {"hevc", "vp9", "av1"}:
            checks.append(
                _result(
                    "video", "codec", Status.WARN, codec,
                    "H.264 is the safest compatibility choice for phones and editors.",
                )
            )
        else:
            checks.append(
                _result(
                    "video", "codec", Status.FAIL, codec,
                    "Re-export as H.264 in an MP4 container.",
                )
            )

        pixel_format = str(video.get("pix_fmt") or "unknown").lower()
        if pixel_format == "yuv420p":
            checks.append(_result("video", "pixel format", Status.PASS, pixel_format))
        elif pixel_format in {"yuvj420p", "nv12"}:
            checks.append(
                _result(
                    "video", "pixel format", Status.WARN, pixel_format,
                    "Convert to yuv420p for the widest phone compatibility.",
                )
            )
        else:
            checks.append(
                _result(
                    "video", "pixel format", Status.FAIL, pixel_format,
                    "Non-yuv420p files may not play on some phones. "
                    "Re-export with yuv420p (8-bit 4:2:0).",
                )
            )

        fps = parse_frame_rate(video)
        if fps is None:
            checks.append(
                _result("video", "frame rate", Status.FAIL, "unknown",
                        "Re-export with a constant frame rate.")
            )
        elif 23 <= fps <= 61:
            checks.append(_result("video", "frame rate", Status.PASS, f"{fps:.3f} fps"))
        else:
            checks.append(
                _result(
                    "video", "frame rate", Status.WARN, f"{fps:.3f} fps",
                    "24, 25, 30, 50 or 60 fps is usually easier for platforms to process.",
                )
            )

        bitrate = info.overall_bitrate
        try:
            stream_bitrate = int(video.get("bit_rate") or 0) or None
        except (TypeError, ValueError):
            stream_bitrate = None
        measured_bitrate = stream_bitrate or bitrate
        if not measured_bitrate:
            checks.append(
                _result("video", "bitrate", Status.WARN, "unknown",
                        "Check the export bitrate manually.")
            )
        else:
            mbps = measured_bitrate / 1_000_000
            # A deliberately conservative quality floor for 720p-class vertical
            # video. This is advice, not a platform rule.
            low = width * height >= 720 * 1280 and mbps < 2.5
            checks.append(
                _result(
                    "video", "bitrate", Status.WARN if low else Status.PASS,
                    f"{mbps:.2f} Mbit/s",
                    "The bitrate looks low for this resolution; check for blockiness."
                    if low else "",
                )
            )

    audio = info.audio
    if not audio:
        checks.append(
            _result(
                "audio", "audio stream", Status.WARN, "none",
                "Add an audio track unless silence is intentional.",
            )
        )
    else:
        codec = str(audio.get("codec_name") or "unknown").lower()
        checks.append(
            _result(
                "audio", "codec",
                Status.PASS if codec == "aac" else Status.WARN,
                codec,
                "" if codec == "aac" else "AAC is the safest choice in MP4.",
            )
        )
        try:
            sample_rate = int(audio.get("sample_rate") or 0)
        except (TypeError, ValueError):
            sample_rate = 0
        checks.append(
            _result(
                "audio", "sample rate",
                Status.PASS if sample_rate in {44100, 48000} else Status.WARN,
                f"{sample_rate} Hz" if sample_rate else "unknown",
                "" if sample_rate in {44100, 48000}
                else "Prefer 44.1 kHz or 48 kHz.",
            )
        )
        try:
            channels = int(audio.get("channels") or 0)
        except (TypeError, ValueError):
            channels = 0
        checks.append(
            _result(
                "audio", "channels",
                Status.PASS if channels in {1, 2} else Status.WARN,
                str(channels) if channels else "unknown",
                "" if channels in {1, 2} else "Mono or stereo is expected for short videos.",
            )
        )
    return checks


def check_audio_analysis(analysis: AudioAnalysis, preset: Preset) -> list[CheckResult]:
    checks: list[CheckResult] = []
    loudness = analysis.integrated_lufs
    if loudness is None:
        checks.append(
            _result("audio", "integrated loudness", Status.WARN, "not measured",
                    "Check loudness manually.")
        )
    else:
        difference = abs(loudness - preset.target_loudness_lufs)
        status = (
            Status.PASS if difference <= 2
            else Status.WARN if difference <= 5
            else Status.FAIL
        )
        checks.append(
            _result(
                "audio", "integrated loudness", status,
                f"{loudness:.1f} LUFS (target about {preset.target_loudness_lufs:.0f} LUFS)",
                "" if status is Status.PASS
                else "Normalize loudness before publishing; platforms may turn loud audio down.",
            )
        )

    peak = analysis.true_peak_dbtp
    if peak is None:
        checks.append(
            _result("audio", "true peak", Status.WARN, "not measured",
                    "Check peaks manually.")
        )
    elif peak <= preset.max_true_peak_dbtp:
        checks.append(
            _result("audio", "true peak", Status.PASS, f"{peak:.1f} dBTP")
        )
    elif peak <= 0:
        checks.append(
            _result(
                "audio", "true peak", Status.WARN, f"{peak:.1f} dBTP",
                "Leave at least 1 dB of true-peak headroom.",
            )
        )
    else:
        checks.append(
            _result(
                "audio", "true peak", Status.FAIL, f"{peak:.1f} dBTP",
                "Reduce peaks to avoid clipping after platform transcoding.",
            )
        )

    longest = max(
        (segment.duration for segment in analysis.silence_segments), default=0.0
    )
    checks.append(
        _result(
            "audio", "long silence",
            Status.WARN if longest >= 2 else Status.PASS,
            _segment_summary(analysis.silence_segments),
            "Confirm long quiet sections are intentional." if longest >= 2 else "",
        )
    )
    return checks


def check_video_analysis(analysis: VideoAnalysis) -> list[CheckResult]:
    checks: list[CheckResult] = []
    longest_black = max(
        (segment.duration for segment in analysis.black_segments), default=0.0
    )
    checks.append(
        _result(
            "frames", "black frames",
            Status.WARN if longest_black >= 0.5 else Status.PASS,
            _segment_summary(analysis.black_segments),
            "Confirm black sections are intentional." if longest_black >= 0.5 else "",
        )
    )
    longest_freeze = max(
        (segment.duration for segment in analysis.freeze_segments), default=0.0
    )
    checks.append(
        _result(
            "frames", "frozen frames",
            Status.WARN if longest_freeze >= 3 else Status.PASS,
            _segment_summary(analysis.freeze_segments),
            "A still image, title card or paused shot can trigger this; verify it is intentional."
            if longest_freeze >= 3 else "",
        )
    )
    return checks


def check_cues(cues: list[Cue], duration: float | None) -> list[CheckResult]:
    checks: list[CheckResult] = []
    checks.append(
        _result(
            "subtitles", "cue count",
            Status.PASS if cues else Status.WARN,
            str(len(cues)),
            "" if cues else "No subtitle cues were found.",
        )
    )
    if not cues:
        return checks

    invalid = [cue for cue in cues if cue.end <= cue.start or cue.start < 0]
    checks.append(
        _result(
            "subtitles", "cue timing",
            Status.FAIL if invalid else Status.PASS,
            f"{len(invalid)} invalid cue(s); first {cues[0].start:.2f} s, "
            f"last ends {max(cue.end for cue in cues):.2f} s",
            "Fix cues whose end is not after their start." if invalid else "",
        )
    )

    ordered = sorted(cues, key=lambda cue: cue.start)
    overlaps = sum(
        1 for previous, current in zip(ordered, ordered[1:], strict=False)
        if current.start < previous.end
    )
    checks.append(
        _result(
            "subtitles", "overlaps",
            Status.WARN if overlaps else Status.PASS,
            f"{overlaps} overlapping transition(s)",
            "Overlaps may be intentional for layered text; verify readability."
            if overlaps else "",
        )
    )

    if duration is not None:
        beyond = [cue for cue in cues if cue.end > duration + 0.05]
        checks.append(
            _result(
                "subtitles", "within video duration",
                Status.FAIL if beyond else Status.PASS,
                f"{len(beyond)} cue(s) end after {duration:.2f} s",
                "Trim or retime cues that run past the video." if beyond else "",
            )
        )

    empty = sum(1 for cue in cues if not cue.text.strip())
    checks.append(
        _result(
            "subtitles", "empty text",
            Status.WARN if empty else Status.PASS,
            f"{empty} empty cue(s)",
            "Remove empty cues or add text." if empty else "",
        )
    )

    long_lines: list[int] = []
    fast_cues: list[float] = []
    for cue in cues:
        lines = [line.strip() for line in cue.text.splitlines() if line.strip()]
        if lines:
            long_lines.append(max(len(line) for line in lines))
        visible_chars = len(re.sub(r"\s+", "", cue.text))
        cue_duration = cue.end - cue.start
        if cue_duration > 0 and visible_chars:
            fast_cues.append(visible_chars / cue_duration)
    max_line = max(long_lines, default=0)
    checks.append(
        _result(
            "subtitles", "longest line",
            Status.WARN if max_line > 24 else Status.PASS,
            f"{max_line} characters",
            "Long lines can be hard to read on a phone; consider splitting them."
            if max_line > 24 else "",
        )
    )
    max_cps = max(fast_cues, default=0.0)
    checks.append(
        _result(
            "subtitles", "reading speed",
            Status.WARN if max_cps > 20 else Status.PASS,
            f"max {max_cps:.1f} characters/s",
            "Some cues may disappear before viewers can read them."
            if max_cps > 20 else "",
        )
    )
    return checks


def check_subtitle_file(path: Path, duration: float | None) -> list[CheckResult]:
    if not path.exists() or not path.is_file():
        return [
            _result("subtitles", "file", Status.FAIL, f"{path} not found",
                    "Check the subtitle path.")
        ]
    try:
        cues = load_subtitles(path)
    except (OSError, SubtitleError) as exc:
        return [
            _result("subtitles", "parse", Status.FAIL, str(exc),
                    "Fix the subtitle file and run the check again.")
        ]
    return [
        _result("subtitles", "parse", Status.PASS, f"{path.name}: {len(cues)} cue(s)")
    ] + check_cues(cues, duration)


def check_credits_file(path: Path) -> list[CheckResult]:
    if not path.exists() or not path.is_file():
        return [
            _result("credits", "file", Status.FAIL, f"{path} not found",
                    "Create a credits file or check the path.")
        ]
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError as exc:
        return [_result("credits", "read", Status.FAIL, str(exc))]
    stripped = text.strip()
    if not stripped:
        return [
            _result("credits", "content", Status.FAIL, "empty",
                    "Add music and asset credits before publishing.")
        ]
    checks = [
        _result("credits", "content", Status.PASS, f"{len(stripped)} characters")
    ]
    lower = stripped.lower()
    mentions_cc_by = "cc by" in lower or "creative commons" in lower
    has_url = "http://" in lower or "https://" in lower
    if mentions_cc_by and not has_url:
        checks.append(
            _result(
                "credits", "CC BY details", Status.WARN,
                "CC BY mentioned without a licence/source URL",
                "Include the title, author, source and licence URL where required.",
            )
        )
    else:
        checks.append(
            _result(
                "credits", "attribution review", Status.WARN,
                "manual confirmation required",
                "Verify every third-party asset has the title, author, source and "
                "licence attribution required by its licence.",
            )
        )
    return checks


def add_metadata(report: Report, info: MediaInfo) -> None:
    report.metadata = {
        "duration_seconds": info.duration,
        "size_bytes": info.size_bytes,
        "format": info.format_name,
        "overall_bitrate": info.overall_bitrate,
        "video_codec": (info.video or {}).get("codec_name"),
        "width": (info.video or {}).get("width"),
        "height": (info.video or {}).get("height"),
        "pixel_format": (info.video or {}).get("pix_fmt"),
        "audio_codec": (info.audio or {}).get("codec_name"),
    }
