import json
import shutil
import subprocess
import sys

import pytest

from shorts_qc.cli import main
from shorts_qc.fix import fix_video
from shorts_qc.probe import ToolError, probe_media

pytestmark = pytest.mark.skipif(
    not shutil.which("ffmpeg") or not shutil.which("ffprobe"),
    reason="ffmpeg/ffprobe not installed",
)


def make_video(path, pixel_format="yuv420p"):
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "testsrc2=size=720x1280:rate=30:duration=3",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=3",
            "-af", "volume=8dB",
            "-shortest",
            "-c:v", "libx264", "-pix_fmt", pixel_format,
            "-c:a", "aac", "-movflags", "+faststart",
            str(path),
        ],
        check=True,
    )


def test_cli_check_json_and_markdown(tmp_path, capsys):
    video = tmp_path / "demo.mp4"
    subtitles = tmp_path / "demo.srt"
    credits = tmp_path / "credits.txt"
    markdown = tmp_path / "report.md"
    make_video(video)
    subtitles.write_text(
        "1\n00:00:00,500 --> 00:00:02,000\nHello\n", encoding="utf-8"
    )
    credits.write_text(
        "Music: Example by Author, CC BY 4.0 https://creativecommons.org/licenses/by/4.0/\n",
        encoding="utf-8",
    )

    exit_code = main(
        [
            "check", str(video),
            "--preset", "youtube-shorts",
            "--subtitles", str(subtitles),
            "--credits", str(credits),
            "--markdown", str(markdown),
            "--json",
        ]
    )
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == payload["exit_code"]
    assert payload["summary"]["FAIL"] == 0
    assert markdown.exists()
    assert "shorts-qc report" in markdown.read_text(encoding="utf-8")


def test_fix_creates_yuv420p_copy_without_overwriting(tmp_path):
    source = tmp_path / "source.mp4"
    output = tmp_path / "fixed.mp4"
    make_video(source, pixel_format="yuv444p")
    original_size = source.stat().st_size

    result = fix_video(source, output, loudness=False)
    assert result == output
    assert source.stat().st_size == original_size
    assert probe_media(output).video["pix_fmt"] == "yuv420p"

    with pytest.raises(ToolError, match="already exists"):
        fix_video(source, output, loudness=False)
    with pytest.raises(ToolError, match="never overwritten"):
        fix_video(source, source, force=True, loudness=False)


def test_module_version():
    result = subprocess.run(
        [sys.executable, "-m", "shorts_qc", "--version"],
        check=True,
        capture_output=True,
        text=True,
    )
    assert result.stdout.strip() == "shorts-qc 0.1.1"
