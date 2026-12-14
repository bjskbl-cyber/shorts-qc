import json

from shorts_qc.analysis import parse_black_segments, parse_ebur128, parse_freeze_segments, parse_silence
from shorts_qc.models import CheckResult, Report, Status
from shorts_qc.probe import parse_frame_rate, parse_probe_json
from shorts_qc.report import render_markdown, render_text


def test_parse_probe_json_and_frame_rate():
    info = parse_probe_json(
        {
            "format": {"duration": "12.5", "size": "123", "bit_rate": "456"},
            "streams": [
                {
                    "codec_type": "video",
                    "codec_name": "h264",
                    "avg_frame_rate": "30000/1001",
                },
                {"codec_type": "audio", "codec_name": "aac"},
            ],
        }
    )
    assert info.duration == 12.5
    assert info.video["codec_name"] == "h264"
    assert info.audio["codec_name"] == "aac"
    assert round(parse_frame_rate(info.video), 2) == 29.97


def test_parse_ffmpeg_analysis_output():
    stderr = """
    silence_start: 1.25
    silence_end: 4.5 | silence_duration: 3.25
    Integrated loudness:
        I:         -15.2 LUFS
    True peak:
        Peak:       -1.3 dBFS
    black_start:0.5 black_end:1.5 black_duration:1
    freeze_start: 3
    freeze_end: 7
    """
    assert parse_ebur128(stderr) == (-15.2, -1.3)
    assert parse_silence(stderr)[0].duration == 3.25
    assert parse_black_segments(stderr)[0].duration == 1.0
    assert parse_freeze_segments(stderr)[0].duration == 4.0


def test_report_exit_codes_and_rendering():
    report = Report(
        video="demo.mp4",
        preset="generic",
        checks=[
            CheckResult("video", "codec", Status.PASS, "h264"),
            CheckResult("audio", "loudness", Status.WARN, "-20 LUFS", "Normalize."),
        ],
    )
    assert report.exit_code() == 0
    assert report.exit_code(strict=True) == 1
    assert "1 PASS, 1 WARN, 0 FAIL" in render_text(report)
    markdown = render_markdown(report)
    assert "| audio | loudness | WARN |" in markdown
    payload = json.loads(json.dumps(report.to_dict(strict=True)))
    assert payload["exit_code"] == 1

    report.checks.append(CheckResult("video", "pixel format", Status.FAIL, "yuv444p"))
    assert report.exit_code() == 1
