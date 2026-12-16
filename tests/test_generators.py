"""Tests for ai_app_exporter.generators."""

from __future__ import annotations

import ast
import json
import tempfile
import unittest
from pathlib import Path

from ai_app_exporter.adapters import create_sample_manifest, load_project
from ai_app_exporter.generators import export_project


class GeneratorsTestCase(unittest.TestCase):
    def test_export_generates_valid_python_and_nextjs_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            manifest = tmp_path / "anything.json"
            manifest.write_text(
                json.dumps(create_sample_manifest("anything")), encoding="utf-8"
            )
            project = load_project(manifest)
            out_dir = tmp_path / "exported"

            result = export_project(project, out_dir)
            self.assertFalse(result.dry_run)
            self.assertIn("backend/app/main.py", result.files_written)
            self.assertIn("frontend/src/app/rules/page.tsx", result.files_written)

            # Every generated Python file must parse cleanly with ast.parse
            for py_file in (out_dir / "backend").rglob("*.py"):
                source = py_file.read_text(encoding="utf-8")
                ast.parse(source, filename=str(py_file))

            # Verify schemas contain converted Pydantic classes & TS interfaces
            schemas_py = (out_dir / "backend" / "app" / "schemas.py").read_text(encoding="utf-8")
            self.assertIn("class Ticket(BaseModel):", schemas_py)
            self.assertIn("resolved: bool = False", schemas_py)

            types_ts = (out_dir / "frontend" / "src" / "lib" / "types.ts").read_text(encoding="utf-8")
            self.assertIn("export interface Ticket {", types_ts)
            self.assertIn("resolved: boolean;", types_ts)

            env_example = (out_dir / ".env.example").read_text(encoding="utf-8")
            self.assertIn("DATABASE_URL=", env_example)
            self.assertIn("Replaced ANYTHING_PROJECT_KEY", env_example)

    def test_dry_run_does_not_write_files_and_overwrite_guard_works(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            manifest = tmp_path / "sample.json"
            manifest.write_text(
                json.dumps(create_sample_manifest("bolt")), encoding="utf-8"
            )
            project = load_project(manifest)
            out_dir = tmp_path / "dry-out"

            dry_res = export_project(project, out_dir, dry_run=True)
            self.assertTrue(dry_res.dry_run)
            self.assertGreater(len(dry_res.files_written), 10)
            self.assertFalse(out_dir.exists())

            # Create non-empty directory and test overwrite guard
            out_dir.mkdir(parents=True)
            (out_dir / "existing.txt").write_text("keep", encoding="utf-8")

            with self.assertRaises(FileExistsError):
                export_project(project, out_dir, overwrite=False)

            overwrite_res = export_project(project, out_dir, overwrite=True)
            self.assertFalse(overwrite_res.dry_run)
            self.assertTrue((out_dir / "backend" / "app" / "main.py").is_file())


if __name__ == "__main__":
    unittest.main()
