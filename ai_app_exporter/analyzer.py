"""Vendor lock-in analyzer and portability scorer."""

from __future__ import annotations

from datetime import datetime, timezone

from .models import LockInFinding, MigrationReport, SourceProject

PROPRIETARY_ENV_REPLACEMENTS: dict[str, tuple[str, str]] = {
    "ANYTHING_PROJECT_KEY": ("DATABASE_URL", "Replace hosted Anything project store with standard PostgreSQL/SQLite URL"),
    "ANYTHING_API_KEY": ("JWT_SECRET_KEY", "Replace hosted Anything auth/API token with local JWT signing secret"),
    "ANYTHING_CLOUD_URL": ("NEXT_PUBLIC_API_URL", "Point frontend to self-hosted FastAPI backend URL"),
    "LOVABLE_API_KEY": ("NEXT_PUBLIC_API_URL", "Replace Lovable Cloud key with self-hosted FastAPI endpoint"),
    "LOVABLE_PROJECT_ID": ("APP_ENV", "Replace proprietary Lovable project ID with standard environment config"),
    "BOLT_TOKEN": ("APP_ENV", "Remove Bolt runtime token"),
    "REPLIT_DB_URL": ("DATABASE_URL", "Replace Replit KV database URL with portable DATABASE_URL"),
}

BINDING_PATTERNS: tuple[tuple[str, str, str, str, str], ...] = (
    ("db.", "database", "medium", "FastAPI SQLite/SQLAlchemy store", "auto-migrated"),
    ("entities.", "database", "medium", "FastAPI Pydantic + JSON/SQL store", "auto-migrated"),
    ("auth.", "auth", "high", "FastAPI JWT / OAuth2 Bearer dependency", "shimmed"),
    ("ai.", "ai-inference", "medium", "OpenAI-compatible / LiteLLM client via OPENAI_API_KEY", "shimmed"),
    ("storage.", "storage", "medium", "S3-compatible / local filesystem upload adapter", "manual-review"),
    ("webhook", "webhooks", "high", "FastAPI webhook router + HMAC verification", "manual-review"),
    ("webcontainer", "runtime", "low", "Docker Compose (Node 20 + Python 3.12)", "auto-migrated"),
)


def analyze_project(project: SourceProject) -> MigrationReport:
    """Inspect a SourceProject for vendor lock-in primitives and map portable targets."""
    findings: list[LockInFinding] = []

    # 1. Proprietary SDK dependencies
    for sdk in project.proprietary_sdks:
        low = sdk.lower()
        is_hosted_auth = "auth" in low
        findings.append(
            LockInFinding(
                category="auth" if is_hosted_auth else "sdk",
                severity="high",
                source_symbol=sdk,
                portable_target=(
                    "Standard FastAPI JWT/OAuth2 + Next.js fetch client"
                    if is_hosted_auth
                    else "Typed Next.js fetch client (`src/lib/api-client.ts`) + FastAPI router"
                ),
                status="shimmed" if is_hosted_auth else "auto-migrated",
                message=(
                    f"Removed closed platform SDK '{sdk}' and replaced with open REST contracts."
                ),
                file_hint="package.json",
            )
        )

    # 2. Endpoint proprietary bindings
    for ep in project.endpoints:
        binding = ep.proprietary_binding or ""
        if not binding:
            continue
        low_b = binding.lower()
        matched = False
        for token, category, severity, target, status in BINDING_PATTERNS:
            if token in low_b:
                findings.append(
                    LockInFinding(
                        category=category,
                        severity=severity,
                        source_symbol=binding,
                        portable_target=target,
                        status=status,
                        message=(
                            f"Endpoint {ep.method} {ep.path} bound to '{binding}' -> mapped to {target}."
                        ),
                        file_hint=f"backend/app/routes.py ({ep.method} {ep.path})",
                    )
                )
                matched = True
                break
        if not matched:
            findings.append(
                LockInFinding(
                    category="custom-binding",
                    severity="medium",
                    source_symbol=binding,
                    portable_target="FastAPI route handler stub",
                    status="manual-review",
                    message=(
                        f"Endpoint {ep.method} {ep.path} uses unrecognized binding '{binding}'; scaffolded FastAPI stub."
                    ),
                    file_hint=f"backend/app/routes.py ({ep.method} {ep.path})",
                )
            )

    # 3. Proprietary environment variables
    for env in project.env_vars:
        upper = env.name.upper()
        if upper in PROPRIETARY_ENV_REPLACEMENTS:
            target_var, note = PROPRIETARY_ENV_REPLACEMENTS[upper]
            findings.append(
                LockInFinding(
                    category="environment",
                    severity="medium",
                    source_symbol=env.name,
                    portable_target=target_var,
                    status="auto-migrated",
                    message=f"{env.name} -> {target_var}: {note}.",
                    file_hint=".env.example",
                )
            )
        elif any(
            prefix in upper
            for prefix in ("ANYTHING_", "LOVABLE_", "BASE44_", "BOLT_", "REPLIT_", "BLINK_")
        ):
            findings.append(
                LockInFinding(
                    category="environment",
                    severity="medium",
                    source_symbol=env.name,
                    portable_target="APP_CUSTOM_SECRET",
                    status="manual-review",
                    message=f"Vendor-specific env var '{env.name}' flagged for credential rotation.",
                    file_hint=".env.example",
                )
            )

    # 4. Authenticated pages without portable auth config
    auth_pages = [p for p in project.pages if p.auth_required]
    if auth_pages and not any(f.category == "auth" for f in findings):
        findings.append(
            LockInFinding(
                category="auth",
                severity="medium",
                source_symbol="page.auth_required",
                portable_target="FastAPI Bearer token middleware + Next.js session guard",
                status="shimmed",
                message=(
                    f"{len(auth_pages)} protected route(s) scaffolded with portable auth guard placeholders."
                ),
                file_hint="frontend/src/app/",
            )
        )

    auto_count = sum(1 for f in findings if f.status == "auto-migrated")
    shimmed_count = sum(1 for f in findings if f.status == "shimmed")
    manual_count = sum(1 for f in findings if f.status == "manual-review")

    # Portability score starts at 100 and deducts weighted risk for shimmed/manual items
    penalty = (shimmed_count * 6) + (manual_count * 14) + (auto_count * 2)
    score = max(15, min(100, 100 - penalty))

    return MigrationReport(
        project_name=project.name,
        source_platform=project.platform,
        portability_score=score,
        total_findings=len(findings),
        auto_migrated_count=auto_count,
        shimmed_count=shimmed_count,
        manual_review_count=manual_count,
        findings=findings,
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    )
