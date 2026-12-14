import pytest

from shorts_qc.subtitles import SubtitleError, parse_ass, parse_srt


def test_parse_ass_with_custom_format_and_tags():
    text = """[Script Info]
Title: Demo

[Events]
Format: Start, End, Style, Text
Dialogue: 0:00:01.00,0:00:03.50,Default,{\\pos(360,1100)}Hello\\Nworld
Dialogue: 0:00:04.00,0:00:05.25,Default,Second line
"""
    cues = parse_ass(text)
    assert len(cues) == 2
    assert cues[0].start == 1.0
    assert cues[0].end == 3.5
    assert cues[0].text == "Hello\nworld"
    assert cues[1].text == "Second line"


def test_parse_ass_default_format():
    text = """[Events]
Dialogue: 0,0:00:00.50,0:00:02.00,Default,,0,0,0,,Text, with comma
"""
    cues = parse_ass(text)
    assert cues[0].text == "Text, with comma"


def test_parse_srt():
    text = """1
00:00:01,000 --> 00:00:03,250
Hello <b>world</b>

2
00:00:04.000 --> 00:00:05.000
Second
"""
    cues = parse_srt(text)
    assert [(cue.start, cue.end, cue.text) for cue in cues] == [
        (1.0, 3.25, "Hello world"),
        (4.0, 5.0, "Second"),
    ]


def test_parse_srt_rejects_malformed_block():
    with pytest.raises(SubtitleError):
        parse_srt("not a subtitle")
