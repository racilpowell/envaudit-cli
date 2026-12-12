import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import envaudit


class DuplicateJsonTests(unittest.TestCase):
    def test_duplicate_warning_is_in_json_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / ".env"
            schema = root / "required.env"
            target.write_text("MODE=dev\nMODE=prod\n", encoding="utf-8")
            schema.write_text("MODE=\n", encoding="utf-8")
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = envaudit.main([str(target), str(schema), "--json"])
        payload = json.loads(buffer.getvalue())
        self.assertEqual(code, 0)
        self.assertEqual(payload["summary"]["warnings"], 1)
        self.assertEqual(payload["issues"][0]["kind"], "duplicate")
