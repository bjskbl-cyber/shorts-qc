from shorts_qc.analysis import AudioAnalysis, Segment, VideoAnalysis
from shorts_qc.checks import (
    check_audio_analysis,
    check_credits_file,
    check_cues,
    check_media,
    check_video_analysis,
)
from shorts_qc.models import Status
from shorts_qc.presets import PRESETS
from shorts_qc.probe import parse_probe_json
from shorts_qc.subtitles import Cue


def sample_info(pixel_format="yuv420p", width=720, height=1280):
    return parse_probe_json(
        {
            "format": {
                "duration": "60.0",
                "size": "10000000",
                "format_name": "mov,mp4",
                "bit_rate": "5000000",
            },
            "streams": [
                {
                    "codec_type": "video",
                    "codec_name": "h264",
                    "width": width,
                    "height": height,
                    "pix_fmt": pixel_format,
                    "avg_frame_rate": "30/1",
                    "bit_rate": "4800000",
                },
                {
                    "codec_type": "audio",
                    "codec_name": "aac",
                    "sample_rate": "48000",
                    "channels": 2,
                },
            ],
        }
    )


def by_name(checks):
    return {check.name: check for check in checks}


def test_good_vertical_media_passes_core_checks():
    checks = by_name(check_media(sample_info(), PRESETS["youtube-shorts"], None))
    assert checks["duration"].status is Status.PASS
    assert checks["resolution / aspect ratio"].status is Status.PASS
    assert checks["pixel format"].status is Status.PASS
    assert checks["codec"].status is Status.PASS


def test_yuv444p_fails_pixel_format():
    checks = by_name(
        check_media(sample_info(pixel_format="yuv444p"), PRESETS["youtube-shorts"], None)
    )
    assert checks["pixel format"].status is Status.FAIL
    assert "phones" in checks["pixel format"].recommendation


def test_duration_override():
    checks = by_name(check_media(sample_info(), PRESETS["generic"], 30))
    assert checks["duration"].status is Status.FAIL


def test_audio_analysis_thresholds():
    preset = PRESETS["youtube-shorts"]
    good = by_name(
        check_audio_analysis(
            AudioAnalysis(-14.5, -1.5, []), preset
        )
    )
    assert good["integrated loudness"].status is Status.PASS
    assert good["true peak"].status is Status.PASS

    bad = by_name(
        check_audio_analysis(
            AudioAnalysis(-28.0, 0.5, [Segment(1, 5)]), preset
        )
    )
    assert bad["integrated loudness"].status is Status.FAIL
    assert bad["true peak"].status is Status.FAIL
    assert bad["long silence"].status is Status.WARN


def test_video_analysis_warns_on_black_and_freeze():
    checks = by_name(
        check_video_analysis(
            VideoAnalysis([Segment(0, 1)], [Segment(2, 6)])
        )
    )
    assert checks["black frames"].status is Status.WARN
    assert checks["frozen frames"].status is Status.WARN


def test_cue_checks_overlap_beyond_and_speed():
    cues = [
        Cue(0, 2, "short"),
        Cue(1.5, 3, "x" * 50),
        Cue(9, 11, ""),
    ]
    checks = by_name(check_cues(cues, duration=10))
    assert checks["overlaps"].status is Status.WARN
    assert checks["within video duration"].status is Status.FAIL
    assert checks["empty text"].status is Status.WARN
    assert checks["longest line"].status is Status.WARN
    assert checks["reading speed"].status is Status.WARN


def test_credits_cc_by_without_url_warns(tmp_path):
    credits = tmp_path / "credits.txt"
    credits.write_text("Music by Someone, CC BY 4.0\n", encoding="utf-8")
    checks = by_name(check_credits_file(credits))
    assert checks["content"].status is Status.PASS
    assert checks["CC BY details"].status is Status.WARN
