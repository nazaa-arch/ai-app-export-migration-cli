"""End-to-end CLI tests for ai_app_exporter.cli."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from ai_app_exporter.cli import main


class CliTestCase(unittest.TestCase):
    def _run_cli(self, *args: str) -> tuple[int, str, str]:
        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()
        with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
            code = main(args)
        return code, stdout_buf.getvalue(), stderr_buf.getvalue()

    def test_init_sample_inspect_export_and_verify_workflow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            sample_file = tmp_path / "anything.json"
            out_dir = tmp_path / "portable-repo"

            code, out, _ = self._run_cli("init-sample", str(sample_file), "--platform", "anything")
            self.assertEqual(code, 0)
            self.assertTrue(sample_file.is_file())
            self.assertIn("Sample anything manifest written", out)

            code, out, _ = self._run_cli("inspect", str(sample_file), "--json")
            self.assertEqual(code, 0)
            inspect_payload = json.loads(out)
            self.assertEqual(inspect_payload["source_platform"], "anything")
            self.assertGreater(inspect_payload["total_findings"], 0)

            code, out, _ = self._run_cli("export", str(sample_file), "--out", str(out_dir), "--json")
            self.assertEqual(code, 0)
            export_payload = json.loads(out)
            self.assertFalse(export_payload["dry_run"])
            self.assertGreater(export_payload["files_count"], 10)

            code, out, _ = self._run_cli("verify", str(out_dir), "--json")
            self.assertEqual(code, 0)
            verify_payload = json.loads(out)
            self.assertTrue(verify_payload["passed"])

    def test_cli_returns_nonzero_on_missing_source(self) -> None:
        code, _, err = self._run_cli("inspect", "/missing/file.json")
        self.assertEqual(code, 1)
        self.assertIn("Error:", err)


if __name__ == "__main__":
    unittest.main()
