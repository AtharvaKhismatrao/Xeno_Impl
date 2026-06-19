"""Issue/result data structures shared across the validation engine."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Severity(str, Enum):
    ERROR = "error"      # row is rejected from the cleaned output
    WARNING = "warning"  # row is kept but flagged for review
    INFO = "info"        # value was auto-normalised (e.g. reformatted)


# Lightweight tuple returned by individual validators; the engine enriches it
# with row/column/value context to build a full Issue.
Violation = tuple[Severity, str, str]  # (severity, rule, message)


@dataclass
class Issue:
    row: int            # 1-based data row number (header excluded)
    column: str
    rule: str           # machine code, e.g. "phone.length"
    severity: Severity
    message: str
    value: str | None = None  # original offending value

    def as_dict(self) -> dict:
        return {
            "row": self.row,
            "column": self.column,
            "rule": self.rule,
            "severity": self.severity.value,
            "message": self.message,
            "value": self.value,
        }


@dataclass
class RowResult:
    row: int
    cleaned: dict[str, str]
    issues: list[Issue] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        """A row is valid (kept) when it has no ERROR-level issues."""
        return not any(i.severity is Severity.ERROR for i in self.issues)

    @property
    def error_reasons(self) -> str:
        return " | ".join(
            f"{i.column}: {i.message}" for i in self.issues if i.severity is Severity.ERROR
        )
