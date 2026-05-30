"""Audit dotenv files against a required-key schema."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


@dataclass(frozen=True)
class Issue:
    """One audit finding."""

    level: str
    kind: str
    key: str
    message: str
    line: int | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "level": self.level,
            "kind": self.kind,
            "key": self.key,
            "line": self.line,
            "message": self.message,
        }


@dataclass
class ParsedEnv:
    """A parsed dotenv file plus non-fatal parse issues."""

    path: Path
    values: dict[str, str] = field(default_factory=dict)
    lines: dict[str, int] = field(default_factory=dict)
    issues: list[Issue] = field(default_factory=list)

    @property
    def keys(self) -> set[str]:
        return set(self.values)


@dataclass
class AuditReport:
    """Result of comparing a target file with a schema file."""

    target: ParsedEnv
    schema: ParsedEnv
    issues: list[Issue]

    def counts(self) -> dict[str, int]:
        errors = sum(1 for issue in self.issues if issue.level == "error")
        warnings = sum(1 for issue in self.issues if issue.level == "warning")
        return {"errors": errors, "warnings": warnings, "checked": len(self.schema.values)}

    def as_dict(self) -> dict[str, object]:
        return {
            "target": str(self.target.path),
            "schema": str(self.schema.path),
            "summary": self.counts(),
            "issues": [issue.as_dict() for issue in self.issues],
        }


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


def audit_env(
    target: ParsedEnv,
    schema: ParsedEnv,
    *,
    allow_extra: bool = False,
    strict: bool = False,
) -> AuditReport:
    """Compare target keys with the schema and return a sorted report."""
    issues: list[Issue] = list(schema.issues) + list(target.issues)
    required = set(schema.values)
    present = set(target.values)

    if not required and not schema.issues:
        issues.append(Issue("error", "schema-empty", "<schema>", "schema contains no required keys"))

    for key in sorted(required - present):
        issues.append(Issue("error", "missing", key, "required key is missing"))

    for key in sorted(required & present):
        if target.values[key] == "":
            issues.append(Issue("error", "empty", key, "required value is empty", target.lines.get(key)))

    if not allow_extra:
        level = "error" if strict else "warning"
        for key in sorted(present - required):
            issues.append(Issue(level, "extra", key, "key is not in schema", target.lines.get(key)))

    issues.sort(key=lambda issue: (issue.level != "error", issue.key, issue.kind))
    return AuditReport(target=target, schema=schema, issues=issues)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="envaudit",
        description="Audit a dotenv file against a required-key schema.",
    )
    parser.add_argument("target", type=Path, help="dotenv file to inspect")
    parser.add_argument("schema", type=Path, help="dotenv file whose keys are required")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--allow-extra", action="store_true", help="ignore keys absent from the schema")
    mode.add_argument("--strict", action="store_true", help="treat extra keys as errors")
    parser.add_argument("--json", action="store_true", dest="as_json", help="emit a JSON report")
    return parser


def format_text(report: AuditReport) -> str:
    lines: list[str] = []
    for issue in report.issues:
        location = f" line {issue.line}" if issue.line is not None else ""
        lines.append(f"{issue.level.upper():5} {issue.kind:10} {issue.key}{location} {issue.message}")
    counts = report.counts()
    lines.append(
        f"{counts['errors']} error(s), {counts['warnings']} warning(s), {counts['checked']} key(s) checked"
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        target = parse_env(args.target)
        schema = parse_env(args.schema)
    except OSError as exc:
        print(f"envaudit: {exc}", file=sys.stderr)
        return 2
    report = audit_env(target, schema, allow_extra=args.allow_extra, strict=args.strict)
    if args.as_json:
        print(json.dumps(report.as_dict(), indent=2))
    else:
        print(format_text(report))
    return 1 if report.counts()["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
