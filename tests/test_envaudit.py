import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import envaudit


def write_env(root: Path, name: str, text: str) -> Path:
    path = root / name
    path.write_text(text, encoding="utf-8")
    return path


class ParseEnvTests(unittest.TestCase):
    def test_parses_export_quotes_and_comments(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_env(
                Path(tmp),
                ".env",
                "# comment\nexport API_KEY=\"abc123\"\nEMPTY=\n",
            )
            parsed = envaudit.parse_env(path)
        self.assertEqual(parsed.values["API_KEY"], "abc123")
        self.assertEqual(parsed.values["EMPTY"], "")
        self.assertEqual(parsed.issues, [])

    def test_duplicate_key_warns_and_last_wins(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_env(Path(tmp), ".env", "MODE=dev\nMODE=prod\n")
            parsed = envaudit.parse_env(path)
        self.assertEqual(parsed.values["MODE"], "prod")
        self.assertEqual(len(parsed.issues), 1)
        self.assertEqual(parsed.issues[0].kind, "duplicate")


class AuditEnvTests(unittest.TestCase):
    def test_reports_missing_empty_and_extra(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = write_env(root, ".env", "API_KEY=\nDEBUG=1\n")
            schema = write_env(root, "required.env", "API_KEY=\nSECRET_KEY=\n")
            report = envaudit.audit_env(envaudit.parse_env(target), envaudit.parse_env(schema))
        kinds = {issue.kind for issue in report.issues}
        self.assertEqual(kinds, {"empty", "missing", "extra"})
        self.assertEqual(report.counts()["errors"], 2)
        self.assertEqual(report.counts()["warnings"], 1)

    def test_strict_promotes_extra_to_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = write_env(root, ".env", "API_KEY=abc\nDEBUG=1\n")
            schema = write_env(root, "required.env", "API_KEY=\n")
            report = envaudit.audit_env(
                envaudit.parse_env(target),
                envaudit.parse_env(schema),
                strict=True,
            )
        self.assertEqual(report.counts()["errors"], 1)
        self.assertEqual(report.issues[0].kind, "extra")


class CliTests(unittest.TestCase):
    def test_json_output_and_exit_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = write_env(root, ".env", "API_KEY=\n")
            schema = write_env(root, "required.env", "API_KEY=\nSECRET_KEY=\n")
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = envaudit.main([str(target), str(schema), "--json"])
        payload = json.loads(buffer.getvalue())
        self.assertEqual(code, 1)
        self.assertEqual(payload["summary"]["errors"], 2)
        self.assertEqual(payload["summary"]["checked"], 2)
