"""Tests for ai_app_exporter.analyzer and ai_app_exporter.verifier."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from ai_app_exporter.adapters import create_sample_manifest, load_project
from ai_app_exporter.analyzer import analyze_project
from ai_app_exporter.generators import export_project
from ai_app_exporter.models import EndpointSpec, EnvVarSpec, PageSpec, SourceProject
from ai_app_exporter.verifier import verify_exported_repo


class AnalyzerAndVerifierTestCase(unittest.TestCase):
    def test_analyze_detects_sdk_auth_db_ai_and_env(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "anything.json"
            manifest.write_text(
                json.dumps(create_sample_manifest("anything")), encoding="utf-8"
            )
            project = load_project(manifest)
            report = analyze_project(project)

            self.assertEqual(report.source_platform, "anything")
            self.assertGreaterEqual(report.total_findings, 5)
            self.assertEqual(
                report.total_findings,
                report.auto_migrated_count + report.shimmed_count + report.manual_review_count,
            )
            self.assertGreaterEqual(report.portability_score, 15)
            self.assertLessEqual(report.portability_score, 100)

            categories = {f.category for f in report.findings}
            self.assertIn("sdk", categories)
            self.assertIn("auth", categories)
            self.assertIn("database", categories)
            self.assertIn("ai-inference", categories)
            self.assertIn("environment", categories)

    def test_analyze_unrecognized_binding_and_vendor_env_flags_manual_review(self) -> None:
        project = SourceProject(
            name="Webhook App",
            slug="webhook-app",
            platform="generic",
            endpoints=[
                EndpointSpec(
                    method="POST",
                    path="/api/hook",
                    proprietary_binding="vendor.customPipeline('sync')",
                )
            ],
            env_vars=[EnvVarSpec(name="BLINK_CUSTOM_TOKEN")],
            pages=[PageSpec(route="/admin", title="Admin", auth_required=True)],
        )
        report = analyze_project(project)
        self.assertEqual(report.manual_review_count, 2)
        self.assertEqual(report.shimmed_count, 1)

    def test_verifier_passes_clean_export_and_fails_on_leaked_sdk(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            manifest = tmp_path / "anything.json"
            manifest.write_text(
                json.dumps(create_sample_manifest("anything")), encoding="utf-8"
            )
            project = load_project(manifest)
            out_dir = tmp_path / "portable"
            export_project(project, out_dir)

            ok_res = verify_exported_repo(out_dir)
            self.assertTrue(ok_res.passed)
            self.assertEqual(ok_res.missing_paths, [])
            self.assertEqual(ok_res.leaked_proprietary_symbols, [])

            # Inject a forbidden SDK reference and verify detection
            client_file = out_dir / "frontend" / "src" / "lib" / "api-client.ts"
            client_file.write_text(
                client_file.read_text(encoding="utf-8") + "\nimport '@anything-ai/sdk';\n",
                encoding="utf-8",
            )
            bad_res = verify_exported_repo(out_dir)
            self.assertFalse(bad_res.passed)
            self.assertTrue(
                any("@anything-ai/" in item for item in bad_res.leaked_proprietary_symbols)
            )

    def test_verifier_fails_for_missing_directory(self) -> None:
        res = verify_exported_repo(Path("/does/not/exist/portable"))
        self.assertFalse(res.passed)
        self.assertGreater(len(res.missing_paths), 0)


if __name__ == "__main__":
    unittest.main()
