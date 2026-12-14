from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .analysis import analyze_audio, analyze_video_frames
from .checks import (
    add_metadata,
    check_audio_analysis,
    check_credits_file,
    check_file,
    check_media,
    check_subtitle_file,
    check_video_analysis,
)
from .fix import fix_video
from .models import CheckResult, Report, Status
from .presets import PRESETS
from .probe import ToolError, probe_media
from .report import render_markdown, render_text


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="shorts-qc",
        description=(
            "Check a short video before publishing: dimensions, codec and "
            "pixel-format compatibility, loudness, silence, black/frozen "
            "frames, subtitles and credits."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    check = subparsers.add_parser("check", help="Run pre-publish quality checks")
    check.add_argument("video", type=Path, help="Video file to check")
    check.add_argument(
        "--preset",
        choices=sorted(PRESETS),
        default="youtube-shorts",
        help="Publishing preset (default: youtube-shorts)",
    )
    check.add_argument(
        "--max-duration",
        type=float,
        default=None,
        metavar="SECONDS",
        help="Override the preset duration recommendation",
    )
    check.add_argument("--subtitles", type=Path, help="Optional .ass or .srt subtitle file")
    check.add_argument("--credits", type=Path, help="Optional credits/attribution text file")
    check.add_argument("--json", action="store_true", help="Print the report as JSON")
    check.add_argument(
        "--markdown",
        type=Path,
        metavar="FILE",
        help="Also write a Markdown report to FILE",
    )
    check.add_argument(
        "--strict",
        action="store_true",
        help="Exit non-zero when any check warns, not only on failures",
    )
    check.add_argument(
        "--skip-frame-analysis",
        action="store_true",
        help="Skip black-frame and frozen-frame analysis",
    )
    check.add_argument(
        "--timeout",
        type=float,
        default=300,
        metavar="SECONDS",
        help="Timeout for each ffmpeg analysis (default: 300)",
    )

    fix = subparsers.add_parser(
        "fix",
        help="Create a compatibility copy (H.264/yuv420p/AAC/faststart)",
    )
    fix.add_argument("video", type=Path, help="Input video; never overwritten")
    fix.add_argument(
        "-o", "--output", type=Path,
        help="Output .mp4 path (default: INPUT.fixed.mp4)",
    )
    fix.add_argument(
        "--force", action="store_true",
        help="Replace the output file if it already exists",
    )
    fix.add_argument(
        "--no-loudness", action="store_true",
        help="Do not apply loudness normalization",
    )
    fix.add_argument(
        "--target-lufs", type=float, default=-14.0,
        help="Integrated loudness target (default: -14)",
    )
    fix.add_argument(
        "--crf", type=int, default=18,
        help="libx264 quality, 0–51; lower is better (default: 18)",
    )
    return parser


def run_check(args: argparse.Namespace) -> int:
    preset = PRESETS[args.preset]
    report = Report(video=str(args.video), preset=args.preset)
    report.checks.extend(check_file(args.video))

    info = None
    if args.video.is_file() and args.video.stat().st_size > 0:
        try:
            info = probe_media(args.video)
        except ToolError as exc:
            report.checks.append(
                CheckResult(
                    "file", "ffprobe", Status.FAIL, str(exc),
                    "Install ffmpeg/ffprobe or re-export a readable media file.",
                )
            )
    if info is not None:
        add_metadata(report, info)
        report.checks.extend(check_media(info, preset, args.max_duration))
        if info.audio:
            try:
                analysis = analyze_audio(args.video, info.duration, timeout=args.timeout)
                report.checks.extend(check_audio_analysis(analysis, preset))
            except ToolError as exc:
                report.checks.append(
                    CheckResult(
                        "audio", "loudness analysis", Status.FAIL, str(exc),
                        "Check that ffmpeg is installed and the audio stream is readable.",
                    )
                )
        if info.video and not args.skip_frame_analysis:
            try:
                frame_analysis = analyze_video_frames(
                    args.video, info.duration, timeout=args.timeout
                )
                report.checks.extend(check_video_analysis(frame_analysis))
            except ToolError as exc:
                report.checks.append(
                    CheckResult(
                        "frames", "frame analysis", Status.WARN, str(exc),
                        "Frame checks were skipped because ffmpeg analysis failed.",
                    )
                )

    duration = info.duration if info else None
    if args.subtitles:
        report.checks.extend(check_subtitle_file(args.subtitles, duration))
    if args.credits:
        report.checks.extend(check_credits_file(args.credits))

    if args.markdown:
        args.markdown.parent.mkdir(parents=True, exist_ok=True)
        args.markdown.write_text(
            render_markdown(report, strict=args.strict), encoding="utf-8"
        )
    if args.json:
        print(json.dumps(report.to_dict(strict=args.strict), ensure_ascii=False, indent=2))
    else:
        print(render_text(report, strict=args.strict), end="")
    return report.exit_code(strict=args.strict)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "check":
            return run_check(args)
        if args.command == "fix":
            output = fix_video(
                args.video,
                args.output,
                force=args.force,
                loudness=not args.no_loudness,
                target_lufs=args.target_lufs,
                crf=args.crf,
            )
            print(f"Wrote {output}")
            print("Run `shorts-qc check` on the new file before publishing.")
            return 0
    except ToolError as exc:
        print(f"shorts-qc: error: {exc}", file=sys.stderr)
        return 2
    parser.error(f"Unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
