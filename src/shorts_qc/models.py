from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class Status(str, Enum):
    PASS = "PASS"
    WARN = "WARN"
    FAIL = "FAIL"


@dataclass(frozen=True)
class CheckResult:
    category: str
    name: str
    status: Status
    measured: str
    recommendation: str = ""

    def to_dict(self) -> dict[str, str]:
        data = asdict(self)
        data["status"] = self.status.value
        return data


@dataclass
class Report:
    video: str
    preset: str
    checks: list[CheckResult] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def counts(self) -> dict[str, int]:
        return {
            status.value: sum(1 for check in self.checks if check.status is status)
            for status in Status
        }

    def exit_code(self, strict: bool = False) -> int:
        if any(check.status is Status.FAIL for check in self.checks):
            return 1
        if strict and any(check.status is Status.WARN for check in self.checks):
            return 1
        return 0

    def to_dict(self, strict: bool = False) -> dict[str, Any]:
        return {
            "schema_version": 1,
            "tool": "shorts-qc",
            "video": self.video,
            "preset": self.preset,
            "strict": strict,
            "summary": self.counts,
            "exit_code": self.exit_code(strict=strict),
            "metadata": self.metadata,
            "checks": [check.to_dict() for check in self.checks],
        }
