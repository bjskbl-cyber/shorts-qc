from __future__ import annotations

from pathlib import Path

from .probe import ToolError, probe_media, require_tool, run_command


def default_output_path(input_path: Path) -> Path:
    return input_path.with_name(f"{input_path.stem}.fixed.mp4")


def build_fix_command(
    ffmpeg: str,
    input_path: Path,
    output_path: Path,
    *,
    has_audio: bool,
    loudness: bool = True,
    target_lufs: float = -14.0,
    crf: int = 18,
) -> list[str]:
    args = [
        ffmpeg, "-hide_banner", "-nostdin", "-i", str(input_path),
        "-map", "0:v:0",
    ]
    if has_audio:
        args += ["-map", "0:a:0"]
    args += [
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-profile:v", "high",
        "-crf", str(crf),
        "-preset", "medium",
    ]
    if has_audio:
        if loudness:
            args += [
                "-af",
                f"loudnorm=I={target_lufs:g}:TP=-1:LRA=11",
            ]
        args += ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
    args += ["-movflags", "+faststart", str(output_path)]
    return args


def fix_video(
    input_path: Path,
    output_path: Path | None = None,
    *,
    force: bool = False,
    loudness: bool = True,
    target_lufs: float = -14.0,
    crf: int = 18,
    timeout: float = 1800,
) -> Path:
    if not input_path.is_file():
        raise ToolError(f"Input video does not exist: {input_path}")
    output = output_path or default_output_path(input_path)
    if output.resolve() == input_path.resolve():
        raise ToolError("Output must be different from the input; the original is never overwritten.")
    if output.exists() and not force:
        raise ToolError(f"Output already exists: {output}. Pass --force to replace it.")
    if output.suffix.lower() != ".mp4":
        raise ToolError("The fix output must use the .mp4 extension.")
    if not 0 <= crf <= 51:
        raise ToolError("--crf must be between 0 and 51.")
    if not -30 <= target_lufs <= -5:
        raise ToolError("--target-lufs must be between -30 and -5.")

    info = probe_media(input_path)
    if not info.video:
        raise ToolError("Input does not contain a video stream.")
    ffmpeg = require_tool("ffmpeg")
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(f".{output.stem}.tmp{output.suffix}")
    if temporary.exists():
        temporary.unlink()
    command = build_fix_command(
        ffmpeg,
        input_path,
        temporary,
        has_audio=info.audio is not None,
        loudness=loudness,
        target_lufs=target_lufs,
        crf=crf,
    )
    result = run_command(command, timeout=timeout)
    if result.returncode != 0:
        temporary.unlink(missing_ok=True)
        detail = result.stderr.strip().splitlines()[-1] if result.stderr.strip() else "unknown error"
        raise ToolError(f"ffmpeg fix failed: {detail}")
    temporary.replace(output)
    return output
