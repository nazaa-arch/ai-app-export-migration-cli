"""Tests for ai_app_exporter.adapters."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from ai_app_exporter.adapters import (
    create_sample_manifest,
    detect_platform,
    load_project,
)


class AdaptersTestCase(unittest.TestCase):
    def test_load_sample_anything_manifest_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manifest_path = Path(tmp) / "anything.json"
            manifest_path.write_text(
                json.dumps(create_sample_manifest("anything")), encoding="utf-8"
            )

            self.assertEqual(detect_platform(manifest_path), "anything")
            project = load_project(manifest_path)

            self.assertEqual(project.name, "SupportPulse AI CRM")
            self.assertEqual(project.slug, "supportpulse-ai-crm")
            self.assertEqual(project.platform, "anything")
            self.assertEqual(len(project.models), 2)
            self.assertEqual(len(project.endpoints), 3)
            self.assertEqual(len(project.pages), 2)
            self.assertIn("@anything-ai/sdk", project.proprietary_sdks)

    def test_load_directory_with_manifest_and_heuristic_scan(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "my-lovable-export"
            (root / "src" / "pages").mkdir(parents=True)
            (root / "package.json").write_text(
                json.dumps(
                    {
                        "name": "invoice-pilot",
                        "dependencies": {
                            "react": "^19.0.0",
                            "@lovable/cloud-sdk": "^1.0.0",
                        },
                    }
                ),
                encoding="utf-8",
            )
            (root / ".env").write_text("LOVABLE_API_KEY=secret123\nPORT=3000\n", encoding="utf-8")
            (root / "src" / "pages" / "index.tsx").write_text("export default () => null;", encoding="utf-8")
            (root / "src" / "pages" / "billing.tsx").write_text("export default () => null;", encoding="utf-8")

            self.assertEqual(detect_platform(root), "lovable")
            project = load_project(root)

            self.assertEqual(project.slug, "invoice-pilot")
            self.assertIn("@lovable/cloud-sdk", project.proprietary_sdks)
            self.assertEqual([p.route for p in project.pages], ["/billing", "/"])
            self.assertTrue(any(e.name == "LOVABLE_API_KEY" for e in project.env_vars))

    def test_map_style_models_and_string_env_list(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "app.json"
            manifest.write_text(
                json.dumps(
                    {
                        "name": "Quick Notes",
                        "models": {
                            "Note": {
                                "fields": {
                                    "title": "string",
                                    "pinned": {"type": "boolean", "required": False},
                                }
                            }
                        },
                        "env_vars": ["CUSTOM_SECRET"],
                    }
                ),
                encoding="utf-8",
            )
            project = load_project(manifest, platform="generic")
            self.assertEqual(project.models[0].name, "Note")
            self.assertEqual(len(project.models[0].fields), 2)
            self.assertEqual(project.env_vars[0].name, "CUSTOM_SECRET")
            self.assertEqual(project.pages[0].route, "/")

    def test_invalid_inputs_raise_clear_errors(self) -> None:
        with self.assertRaises(FileNotFoundError):
            load_project(Path("/nonexistent/path/to/manifest.json"))

        with tempfile.TemporaryDirectory() as tmp:
            bad_json = Path(tmp) / "bad.json"
            bad_json.write_text("{not valid json", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_project(bad_json)

            array_json = Path(tmp) / "list.json"
            array_json.write_text("[1, 2, 3]", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_project(array_json)

            with self.assertRaises(ValueError):
                load_project(bad_json, platform="unknown-builder")


if __name__ == "__main__":
    unittest.main()
