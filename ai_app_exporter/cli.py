"""Command-line interface for ai-app-export-migration-cli."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from . import __version__
from .adapters import SUPPORTED_PLATFORMS, create_sample_manifest, load_project
from .analyzer import analyze_project
from .generators import export_project
from .verifier import verify_exported_repo


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-app-export",
        description=(
            "Anti-lock-in migration CLI: export proprietary AI app-builder projects "
            "into portable Next.js + FastAPI repositories."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    subparsers = parser.add_subparsers(dest="command", required=True)

    # inspect
    p_inspect = subparsers.add_parser(
        "inspect", help="Analyze a proprietary AI app manifest or directory for vendor lock-in."
    )
    p_inspect.add_argument("source", help="Path to builder manifest JSON or project directory")
    p_inspect.add_argument(
        "--platform",
        choices=SUPPORTED_PLATFORMS,
        default="auto",
        help="Source platform adapter (default: auto)",
    )
    p_inspect.add_argument("--json", action="store_true", help="Output report as JSON")

    # export
    p_export = subparsers.add_parser(
        "export", help="Export a proprietary AI app into a portable Next.js + FastAPI repo."
    )
    p_export.add_argument("source", help="Path to builder manifest JSON or project directory")
    p_export.add_argument("--out", required=True, help="Target output repository directory")
    p_export.add_argument(
        "--platform",
        choices=SUPPORTED_PLATFORMS,
        default="auto",
        help="Source platform adapter (default: auto)",
    )
    p_export.add_argument(
        "--dry-run",
        action="store_true",
        help="Compute files and report without writing anything to disk",
    )
    p_export.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow writing into a non-empty output directory",
    )
    p_export.add_argument("--json", action="store_true", help="Output export summary as JSON")

    # init-sample
    p_sample = subparsers.add_parser(
        "init-sample", help="Write a sample proprietary AI app-builder manifest JSON."
    )
    p_sample.add_argument("out_file", help="Destination path for sample manifest JSON")
    p_sample.add_argument(
        "--platform",
        choices=("anything", "lovable", "bolt", "generic"),
        default="anything",
        help="Sample platform flavor (default: anything)",
    )

    # verify
    p_verify = subparsers.add_parser(
        "verify", help="Verify an exported portable repository has no proprietary leaks."
    )
    p_verify.add_argument("repo_dir", help="Path to exported Next.js + FastAPI repository")
    p_verify.add_argument("--json", action="store_true", help="Output verification result as JSON")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    try:
        if args.command == "inspect":
            project = load_project(args.source, platform=args.platform)
            report = analyze_project(project)
            if args.json:
                print(json.dumps(report.to_dict(), indent=2))
            else:
                print(f"Project: {project.name} ({project.platform})")
                print(f"Models: {len(project.models)} | Endpoints: {len(project.endpoints)} | Pages: {len(project.pages)}")
                print(f"Portability Score: {report.portability_score}/100")
                print(
                    f"Findings: {report.total_findings} "
                    f"({report.auto_migrated_count} auto-migrated, "
                    f"{report.shimmed_count} shimmed, {report.manual_review_count} manual review)"
                )
                for finding in report.findings:
                    print(f"  - [{finding.status}] {finding.source_symbol} -> {finding.portable_target}")
            return 0

        if args.command == "export":
            project = load_project(args.source, platform=args.platform)
            report = analyze_project(project)
            result = export_project(
                project,
                args.out,
                report=report,
                dry_run=args.dry_run,
                overwrite=args.overwrite,
            )
            if args.json:
                payload = {
                    "output_dir": result.output_dir,
                    "dry_run": result.dry_run,
                    "files_count": len(result.files_written),
                    "files_written": result.files_written,
                    "report": result.report.to_dict(),
                }
                print(json.dumps(payload, indent=2))
            else:
                mode = "DRY RUN" if result.dry_run else "EXPORTED"
                print(f"[{mode}] {project.name} -> {result.output_dir}")
                print(f"Portability Score: {result.report.portability_score}/100")
                print(f"Files ({len(result.files_written)}):")
                for rel in result.files_written:
                    print(f"  - {rel}")
            return 0

        if args.command == "init-sample":
            out_file = Path(args.out_file)
            out_file.parent.mkdir(parents=True, exist_ok=True)
            manifest = create_sample_manifest(platform=args.platform)
            out_file.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
            print(f"Sample {args.platform} manifest written to {out_file}")
            return 0

        if args.command == "verify":
            res = verify_exported_repo(args.repo_dir)
            if args.json:
                print(json.dumps(res.to_dict(), indent=2))
            else:
                status = "PASS" if res.passed else "FAIL"
                print(f"[{status}] Verified {res.repo_dir} ({res.checked_files} files scanned)")
                if res.missing_paths:
                    print("Missing required paths:")
                    for m in res.missing_paths:
                        print(f"  - {m}")
                if res.leaked_proprietary_symbols:
                    print("Leaked proprietary symbols:")
                    for leak in res.leaked_proprietary_symbols:
                        print(f"  - {leak}")
                if res.warnings:
                    print("Warnings:")
                    for w in res.warnings:
                        print(f"  - {w}")
            return 0 if res.passed else 2

    except (FileNotFoundError, FileExistsError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
