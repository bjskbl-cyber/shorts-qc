from __future__ import annotations

from .models import Report, Status

_ICONS = {Status.PASS: "PASS", Status.WARN: "WARN", Status.FAIL: "FAIL"}


def render_text(report: Report, strict: bool = False) -> str:
    counts = report.counts
    lines = [
        f"shorts-qc report: {report.video}",
        f"Preset: {report.preset}" + (" (strict)" if strict else ""),
        (
            f"Summary: {counts['PASS']} PASS, {counts['WARN']} WARN, "
            f"{counts['FAIL']} FAIL"
        ),
        "",
    ]
    current_category = None
    for check in report.checks:
        if check.category != current_category:
            current_category = check.category
            lines.append(f"[{current_category}]")
        line = f"  {_ICONS[check.status]:4} {check.name}: {check.measured}"
        lines.append(line)
        if check.recommendation:
            lines.append(f"       -> {check.recommendation}")
    return "\n".join(lines) + "\n"


def _escape_cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", "<br>")


def render_markdown(report: Report, strict: bool = False) -> str:
    counts = report.counts
    lines = [
        "# shorts-qc report",
        "",
        f"- Video: `{report.video}`",
        f"- Preset: `{report.preset}`",
        f"- Strict: `{'yes' if strict else 'no'}`",
        (
            f"- Summary: **{counts['PASS']} PASS**, **{counts['WARN']} WARN**, "
            f"**{counts['FAIL']} FAIL**"
        ),
        "",
        "| Category | Check | Status | Measured | Recommendation |",
        "|---|---|---|---|---|",
    ]
    for check in report.checks:
        lines.append(
            "| "
            + " | ".join(
                _escape_cell(value)
                for value in (
                    check.category,
                    check.name,
                    check.status.value,
                    check.measured,
                    check.recommendation,
                )
            )
            + " |"
        )
    lines.append("")
    return "\n".join(lines)
