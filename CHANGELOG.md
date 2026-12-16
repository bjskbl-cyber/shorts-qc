# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.1] - 2026-12-16

### Added

- PyPI packaging: install with `pipx install shorts-qc`.

## [0.1.0] - 2026-12-14

### Added

- `shorts-qc check` for duration, dimensions, aspect ratio, codec, pixel
  format, frame rate, bitrate, audio stream details, EBU R128 loudness,
  true peak, long silence, black frames and frozen frames.
- YouTube Shorts, Douyin, TikTok and generic presets.
- ASS/SRT subtitle timing, overlap, duration, empty-cue, line-length and
  reading-speed checks.
- Credits-file presence and basic attribution review prompts.
- Text, JSON and Markdown reports with PASS/WARN/FAIL results and
  automation-friendly exit codes.
- `shorts-qc fix` to create a new H.264/yuv420p/AAC/faststart MP4 copy with
  optional loudness normalization, without overwriting the source.
