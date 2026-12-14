# Contributing

Thanks for helping improve `shorts-qc`.

## Development setup

Requirements: Python 3.10+, ffmpeg and ffprobe.

```bash
python -m pip install -e '.[dev]'
python -m pytest
python -m compileall -q src tests
```

## Guidelines

- Keep runtime dependencies to the Python standard library plus
  ffmpeg/ffprobe unless there is a strong reason to add one.
- Add or update tests for behavior changes.
- Do not commit private videos, personal paths, email addresses, credentials or
  copyrighted media. Integration tests should generate temporary media.
- Preset values must be described as recommendations unless they are backed by
  current official platform documentation.
- Warnings should explain what was measured and what the creator can do next.
- The `fix` command must never overwrite its input by default.

## Pull requests

Describe the problem, the change, and the tests you ran. Small, focused pull
requests are easier to review.
