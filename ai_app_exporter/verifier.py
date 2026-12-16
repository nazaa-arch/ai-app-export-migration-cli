"""Verifier for exported portable Next.js + FastAPI repositories."""

from __future__ import annotations

import json
from pathlib import Path

from .models import VerificationResult

REQUIRED_PATHS = (
    "backend/requirements.txt",
    "backend/app/main.py",
    "backend/app/routes.py",
    "backend/app/schemas.py",
    "frontend/package.json",
    "frontend/tsconfig.json",
    "frontend/src/lib/api-client.ts",
    "frontend/src/lib/types.ts",
    "frontend/src/app/page.tsx",
    ".env.example",
    "docker-compose.yml",
    "migration-report.json",
)

FORBIDDEN_SDK_TOKENS = (
    "@anything-ai/",
    "@lovable/",
    "base44-sdk",
    "@base44/",
    "@replit/database",
    "REPLIT_DB_URL",
    "ANYTHING_PROJECT_KEY",
)


def verify_exported_repo(repo_dir: Path | str) -> VerificationResult:
    """Validate structure and absence of leaked proprietary SDK imports in an exported repo."""
    root = Path(repo_dir)
    if not root.is_dir():
        return VerificationResult(
            repo_dir=str(root),
            passed=False,
            checked_files=0,
            missing_paths=list(REQUIRED_PATHS),
            warnings=[f"Target directory does not exist: {root}"],
        )

    missing = [rel for rel in REQUIRED_PATHS if not (root / rel).exists()]
    leaked: list[str] = []
    warnings: list[str] = []
    checked = 0

    scan_roots = [root / "frontend" / "src", root / "backend" / "app"]
    for scan_root in scan_roots:
        if not scan_root.is_dir():
            continue
        for file_path in sorted(scan_root.rglob("*")):
            if not file_path.is_file():
                continue
            checked += 1
            text = file_path.read_text(encoding="utf-8", errors="ignore")
            for token in FORBIDDEN_SDK_TOKENS:
                if token in text:
                    rel = file_path.relative_to(root).as_posix()
                    leaked.append(f"{rel}: contains '{token}'")

    pkg_file = root / "frontend" / "package.json"
    if pkg_file.is_file():
        checked += 1
        try:
            pkg = json.loads(pkg_file.read_text(encoding="utf-8"))
            deps = {**(pkg.get("dependencies") or {}), **(pkg.get("devDependencies") or {})}
            for dep in deps:
                for token in FORBIDDEN_SDK_TOKENS:
                    if token in dep:
                        leaked.append(f"frontend/package.json: dependency '{dep}'")
        except json.JSONDecodeError as exc:
            warnings.append(f"Invalid frontend/package.json: {exc}")

    passed = len(missing) == 0 and len(leaked) == 0 and len(warnings) == 0
    return VerificationResult(
        repo_dir=str(root),
        passed=passed,
        checked_files=checked,
        missing_paths=missing,
        leaked_proprietary_symbols=leaked,
        warnings=warnings,
    )
