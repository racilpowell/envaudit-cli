"""Parse dotenv files for auditing."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


@dataclass(frozen=True)
class Issue:
    """One parse finding."""

    level: str
    kind: str
    key: str
    message: str
    line: int | None = None


@dataclass
class ParsedEnv:
    """A parsed dotenv file plus non-fatal parse issues."""

    path: Path
    values: dict[str, str] = field(default_factory=dict)
    lines: dict[str, int] = field(default_factory=dict)
    issues: list[Issue] = field(default_factory=list)


def _unquote(raw: str) -> str:
    value = raw.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


def parse_env(path: Path) -> ParsedEnv:
    """Parse KEY=VALUE lines, keeping the last value for duplicate keys."""
    parsed = ParsedEnv(path=path)
    text = path.read_text(encoding="utf-8")
    for number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        if "=" not in line:
            parsed.issues.append(Issue("error", "invalid", line, "line is not KEY=VALUE", number))
            continue
        key, raw_value = line.split("=", 1)
        key = key.strip()
        if not KEY_RE.match(key):
            parsed.issues.append(
                Issue("error", "invalid-key", key or "<empty>", "key must match [A-Za-z_][A-Za-z0-9_]*", number)
            )
            continue
        if key in parsed.values:
            parsed.issues.append(Issue("warning", "duplicate", key, "duplicate key; last value wins", number))
        parsed.values[key] = _unquote(raw_value)
        parsed.lines[key] = number
    return parsed
