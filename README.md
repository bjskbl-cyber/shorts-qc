# shorts-qc

`shorts-qc` is a small command-line tool that checks a short video before you
publish it. It looks for practical problems that are easy to miss in an
editor: a non-9:16 canvas, a pixel format some phones cannot play, audio that
is much louder or quieter than common platform targets, long silence, black
or frozen sections, subtitle timing mistakes, and missing credits.

It uses Python's standard library plus `ffmpeg`/`ffprobe`. It does not upload
your video anywhere.

> 中文简介：`shorts-qc` 是短视频发布前质检工具，检查竖屏尺寸、编码与
> 像素格式兼容性、响度、静音、黑帧/冻结帧、字幕时间轴和音乐署名文件。
> 工具在本机运行，不上传视频。

## Install in one command

```bash
pipx install git+https://github.com/bjskbl-cyber/shorts-qc.git
# or: python -m pip install git+https://github.com/bjskbl-cyber/shorts-qc.git
```

(PyPI release is prepared; this command will become `pipx install shorts-qc`.)

## What the output looks like

Real run on a 720×1280 test clip:

```console
$ shorts-qc check clip.mp4 --preset youtube-shorts
shorts-qc report: clip.mp4
Preset: youtube-shorts
Summary: 14 PASS, 0 WARN, 1 FAIL

[video]
  PASS duration: 6.000 s
  PASS resolution / aspect ratio: 720×1280; ratio 0.5625
  PASS codec: h264
  PASS pixel format: yuv420p
[audio]
  FAIL integrated loudness: -21.8 LUFS (target about -14 LUFS)
       -> Normalize loudness before publishing; platforms may turn loud audio down.
  PASS true peak: -17.7 dBTP
[frames]
  PASS black frames: none detected
  PASS frozen frames: none detected
```

## Why

A video can look fine in an editor and still fail after export. Common
examples include:

- `yuv444p` or 10-bit output that some phones refuse to play;
- a 720×1280 project exported at the wrong aspect ratio;
- loudness far from the level a platform will normalize toward;
- subtitle cues that overlap, run past the end, or disappear too quickly;
- a credits file that was never prepared for CC BY music or sound effects.

`shorts-qc` turns those checks into one repeatable command with PASS/WARN/FAIL
results and exit codes suitable for scripts and CI.

## Requirements

- Python 3.10 or newer
- `ffmpeg` and `ffprobe` available in `PATH`

Check ffmpeg:

```bash
ffmpeg -version
ffprobe -version
```

## Install

From a source checkout:

```bash
python -m pip install .
```

For development:

```bash
python -m pip install -e '.[dev]'
```

You can also run it without installing:

```bash
PYTHONPATH=src python -m shorts_qc --help
```

## Quick start

Check a vertical video:

```bash
shorts-qc check video.mp4 --preset youtube-shorts
```

Include subtitles and credits:

```bash
shorts-qc check video.mp4 \
  --preset douyin \
  --subtitles video.ass \
  --credits credits.txt
```

Write a Markdown report and print JSON:

```bash
shorts-qc check video.mp4 --markdown report.md --json
```

Treat warnings as failures in automation:

```bash
shorts-qc check video.mp4 --strict
```

Create a compatibility copy without overwriting the original:

```bash
shorts-qc fix video.mp4
# writes video.fixed.mp4
```

The fix command re-encodes to H.264, `yuv420p`, AAC and MP4 faststart, and
applies loudness normalization unless `--no-loudness` is passed. Always check
the fixed copy before publishing; re-encoding cannot restore detail that was
already lost.

## What is checked

### Video

- file exists, is readable and is not empty;
- duration against the selected preset or `--max-duration`;
- resolution and aspect ratio;
- video codec;
- pixel format, with a clear failure for formats other than the widely
  compatible 8-bit 4:2:0 family;
- frame rate;
- overall/video bitrate, with a conservative low-bitrate warning;
- black sections of at least 0.5 seconds;
- frozen sections of at least 3 seconds.

Black/frozen detection is a prompt to review, not proof of a mistake: title
cards, still images and intentional pauses can trigger it.

### Audio

- audio stream presence;
- codec, sample rate and channel count;
- EBU R128 integrated loudness;
- true peak;
- silence segments at or below -50 dB lasting at least 2 seconds.

### Subtitles

ASS and SRT files are checked for:

- parse errors and cue count;
- invalid start/end timing;
- overlapping cues;
- cues ending after the video;
- empty cues;
- lines longer than 24 characters;
- reading speed above 20 characters per second.

These readability thresholds are starting points. Dense technical captions,
song lyrics and large on-screen text may need different limits.

### Credits

The optional credits file must exist and be non-empty. If it mentions CC BY
without a URL, the tool warns. It also reminds you to manually verify title,
author, source and licence attribution for every third-party asset. The tool
cannot determine whether an attribution is legally sufficient.

## Presets

| Preset | Canvas advice | Duration advice |
|---|---|---:|
| `youtube-shorts` | 9:16, at least 720×1280 | ≤ 180 s |
| `douyin` | 9:16, at least 720×1280 | ≤ 600 s |
| `tiktok` | 9:16, at least 720×1280 | ≤ 600 s |
| `generic` | no canvas requirement | no limit |

For vertical presets, 720×1280 and 1080×1920 are recommended. H.264,
`yuv420p`, AAC, 44.1/48 kHz audio, integrated loudness around -14 LUFS and
true peak at or below -1 dBTP are used as practical targets.

These values are recommendations, not a guarantee of any platform's current
acceptance, recommendation or monetization rules. Platforms change their
limits and processing; check the platform's own documentation when a limit
matters. Use `--max-duration` to override the duration advice.

## Exit codes

- `0`: no failures; warnings are allowed unless `--strict` is used.
- `1`: at least one failure, or at least one warning with `--strict`.
- `2`: command-line or tool error, such as missing ffmpeg or an unsafe fix
  output path.

## 中文快速开始

安装后检查竖屏视频：

```bash
shorts-qc check video.mp4 --preset youtube-shorts
```

连同字幕和署名文件一起检查：

```bash
shorts-qc check video.mp4 \
  --preset douyin \
  --subtitles video.ass \
  --credits credits.txt \
  --markdown report.md
```

生成兼容版副本（不会覆盖原片）：

```bash
shorts-qc fix video.mp4
```

预设数值是实用建议，不是平台官方保证。平台规则会变化，重要限制请以平台
最新说明为准。

## Development

```bash
python -m pip install -e '.[dev]'
python -m pytest
python -m compileall -q src tests
```

Integration tests generate tiny temporary videos with ffmpeg and are skipped
when ffmpeg/ffprobe are unavailable.

## Roadmap ideas

- Optional safe-area guides for platform UI overlays.
- Batch checking for a folder of exports.
- Configurable subtitle readability thresholds.
- Two-pass loudness normalization in `fix`.

These are ideas, not promised features or a release schedule.

## License

MIT. See [LICENSE](LICENSE).
