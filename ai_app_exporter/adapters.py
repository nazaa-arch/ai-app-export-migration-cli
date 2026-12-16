"""Adapters for loading proprietary AI app-builder exports into SourceProject IR."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .models import (
    EndpointSpec,
    EnvVarSpec,
    FieldSpec,
    ModelSpec,
    PageSpec,
    SourceProject,
)

SUPPORTED_PLATFORMS = ("auto", "anything", "lovable", "bolt", "generic")

PROPRIETARY_PACKAGE_PREFIXES = (
    "@anything-ai/",
    "anything-",
    "@lovable/",
    "lovable-",
    "base44-",
    "@base44/",
    "@replit/",
    "blink-",
    "@blinkdotnew/",
)

MANIFEST_CANDIDATES = (
    "anything.json",
    "app.anything.json",
    "lovable.json",
    "bolt.json",
    "ai-app.json",
    "project.json",
    "manifest.json",
)


def slugify(value: str) -> str:
    """Convert an arbitrary project name into a clean kebab-case slug."""
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return cleaned or "migrated-ai-app"


def _pascal_case(value: str) -> str:
    parts = re.split(r"[^a-zA-Z0-9]+", value.strip())
    joined = "".join(p[:1].upper() + p[1:] for p in parts if p)
    return joined or "Item"


def detect_platform(source_path: Path) -> str:
    """Heuristically detect the proprietary AI app-builder platform."""
    if source_path.is_file():
        name = source_path.name.lower()
        if "anything" in name:
            return "anything"
        if "lovable" in name:
            return "lovable"
        if "bolt" in name:
            return "bolt"
        try:
            data = json.loads(source_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return "generic"
        if not isinstance(data, dict):
            return "generic"
        return _detect_platform_from_dict(data)

    if source_path.is_dir():
        for fname in ("anything.json", "app.anything.json"):
            if (source_path / fname).exists():
                return "anything"
        if (source_path / "lovable.json").exists():
            return "lovable"
        if (source_path / "bolt.json").exists() or (source_path / ".bolt").exists():
            return "bolt"
        for candidate in MANIFEST_CANDIDATES:
            manifest = source_path / candidate
            if manifest.exists():
                try:
                    data = json.loads(manifest.read_text(encoding="utf-8"))
                    if isinstance(data, dict):
                        return _detect_platform_from_dict(data)
                except (OSError, json.JSONDecodeError):
                    pass
        pkg_file = source_path / "package.json"
        if pkg_file.exists():
            raw = pkg_file.read_text(encoding="utf-8", errors="ignore").lower()
            if "anything" in raw:
                return "anything"
            if "lovable" in raw:
                return "lovable"
            if "bolt" in raw:
                return "bolt"

    return "generic"


def _detect_platform_from_dict(data: dict[str, Any]) -> str:
    explicit = str(data.get("platform") or data.get("builder") or "").strip().lower()
    if explicit in ("anything", "lovable", "bolt", "generic"):
        return explicit

    serialized = json.dumps(data).lower()
    if "@anything-ai" in serialized or "anything.db" in serialized or "anything.auth" in serialized:
        return "anything"
    if "@lovable" in serialized or "lovable.cloud" in serialized:
        return "lovable"
    if "bolt.new" in serialized or "webcontainer" in serialized:
        return "bolt"
    return "generic"


def load_project(source_path: Path | str, platform: str = "auto") -> SourceProject:
    """Load a proprietary AI app-builder manifest or directory into SourceProject."""
    path = Path(source_path)
    if not path.exists():
        raise FileNotFoundError(f"Source path does not exist: {path}")

    if platform not in SUPPORTED_PLATFORMS:
        raise ValueError(
            f"Unsupported platform '{platform}'. Choose from: {', '.join(SUPPORTED_PLATFORMS)}"
        )

    resolved_platform = detect_platform(path) if platform == "auto" else platform

    if path.is_file():
        data = _read_json_object(path)
        return _parse_manifest_dict(data, resolved_platform, str(path))

    # Directory mode: look for a manifest first, otherwise synthesize from workspace files
    for candidate in MANIFEST_CANDIDATES:
        candidate_path = path / candidate
        if candidate_path.is_file():
            data = _read_json_object(candidate_path)
            return _parse_manifest_dict(data, resolved_platform, str(path))

    return _scan_directory_project(path, resolved_platform)


def _read_json_object(file_path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(file_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON manifest in {file_path}: {exc}") from exc

    if not isinstance(payload, dict):
        raise ValueError(f"Manifest root in {file_path} must be a JSON object.")
    return payload


def _parse_manifest_dict(
    data: dict[str, Any], platform: str, source_path: str
) -> SourceProject:
    app_meta = data.get("app") if isinstance(data.get("app"), dict) else {}
    name = str(
        data.get("name")
        or app_meta.get("name")
        or data.get("projectName")
        or "Migrated AI App"
    ).strip()
    slug = slugify(str(data.get("slug") or app_meta.get("slug") or name))
    description = str(
        data.get("description")
        or app_meta.get("description")
        or "Portable Next.js + FastAPI application exported from proprietary builder."
    ).strip()
    version = str(data.get("version") or app_meta.get("version") or "0.1.0")

    models = _parse_models(data.get("models") or data.get("entities") or data.get("database", {}).get("tables"))
    endpoints = _parse_endpoints(data.get("endpoints") or data.get("api") or data.get("actions"))
    pages = _parse_pages(data.get("pages") or data.get("routes") or data.get("screens"))
    env_vars = _parse_env_vars(data.get("env") or data.get("env_vars") or data.get("secrets"))

    raw_deps = _parse_dependencies(data.get("dependencies"))
    proprietary_sdks = [
        dep for dep in raw_deps if _is_proprietary_package(dep)
    ]

    # Also detect proprietary SDK hints embedded in bindings or auth config
    auth_cfg = data.get("auth")
    if isinstance(auth_cfg, dict) and auth_cfg.get("provider"):
        provider = str(auth_cfg["provider"])
        if any(tok in provider.lower() for tok in ("anything", "lovable", "base44", "replit")):
            if provider not in proprietary_sdks:
                proprietary_sdks.append(provider)

    if not pages:
        pages = [
            PageSpec(
                route="/",
                title=name,
                description=description,
                components=["HeroHeader", "EntityExplorer"],
            )
        ]

    return SourceProject(
        name=name,
        slug=slug,
        platform=platform,
        description=description,
        version=version,
        models=models,
        endpoints=endpoints,
        pages=pages,
        env_vars=env_vars,
        raw_dependencies=raw_deps,
        proprietary_sdks=proprietary_sdks,
        source_path=source_path,
    )


def _parse_models(raw_models: Any) -> list[ModelSpec]:
    models: list[ModelSpec] = []
    if isinstance(raw_models, dict):
        # Support map-style {"Lead": {"fields": ...}}
        items = [{"name": k, **(v if isinstance(v, dict) else {"fields": v})} for k, v in raw_models.items()]
    elif isinstance(raw_models, list):
        items = [m for m in raw_models if isinstance(m, dict)]
    else:
        return models

    for item in items:
        raw_name = str(item.get("name") or item.get("table") or "Record")
        model_name = _pascal_case(raw_name)
        fields_raw = item.get("fields") or item.get("columns") or []
        parsed_fields: list[FieldSpec] = []

        if isinstance(fields_raw, dict):
            for fname, fval in fields_raw.items():
                if isinstance(fval, dict):
                    parsed_fields.append(
                        FieldSpec(
                            name=str(fname),
                            field_type=str(fval.get("type") or "string"),
                            required=bool(fval.get("required", True)),
                            default=fval.get("default"),
                            description=str(fval.get("description") or ""),
                        )
                    )
                else:
                    parsed_fields.append(FieldSpec(name=str(fname), field_type=str(fval)))
        elif isinstance(fields_raw, list):
            for f in fields_raw:
                if isinstance(f, dict) and f.get("name"):
                    parsed_fields.append(
                        FieldSpec(
                            name=str(f["name"]),
                            field_type=str(f.get("type") or "string"),
                            required=bool(f.get("required", True)),
                            default=f.get("default"),
                            description=str(f.get("description") or ""),
                        )
                    )

        models.append(
            ModelSpec(
                name=model_name,
                fields=parsed_fields,
                source_table=str(item.get("table") or slugify(raw_name).replace("-", "_")),
                description=str(item.get("description") or ""),
            )
        )
    return models


def _parse_endpoints(raw_endpoints: Any) -> list[EndpointSpec]:
    endpoints: list[EndpointSpec] = []
    if not isinstance(raw_endpoints, list):
        return endpoints

    for ep in raw_endpoints:
        if not isinstance(ep, dict):
            continue
        method = str(ep.get("method") or "GET").upper()
        path = str(ep.get("path") or "/items")
        if not path.startswith("/"):
            path = f"/{path}"
        binding = ep.get("binding") or ep.get("proprietary_binding") or ep.get("handler")
        endpoints.append(
            EndpointSpec(
                method=method,
                path=path,
                summary=str(ep.get("summary") or ep.get("description") or f"{method} {path}"),
                request_model=_pascal_case(ep["request_model"]) if ep.get("request_model") else None,
                response_model=_pascal_case(ep["response_model"]) if ep.get("response_model") else None,
                auth_required=bool(ep.get("auth_required", False)),
                proprietary_binding=str(binding) if binding else None,
            )
        )
    return endpoints


def _parse_pages(raw_pages: Any) -> list[PageSpec]:
    pages: list[PageSpec] = []
    if not isinstance(raw_pages, list):
        return pages

    for page in raw_pages:
        if not isinstance(page, dict):
            continue
        route = str(page.get("route") or page.get("path") or "/")
        if not route.startswith("/"):
            route = f"/{route}"
        title = str(page.get("title") or page.get("name") or "Page")
        comps = page.get("components") or []
        bindings = page.get("data_bindings") or page.get("bindings") or []
        pages.append(
            PageSpec(
                route=route,
                title=title,
                description=str(page.get("description") or ""),
                components=[str(c) for c in comps] if isinstance(comps, list) else [],
                auth_required=bool(page.get("auth_required", False)),
                data_bindings=[str(b) for b in bindings] if isinstance(bindings, list) else [],
            )
        )
    return pages


def _parse_env_vars(raw_env: Any) -> list[EnvVarSpec]:
    env_vars: list[EnvVarSpec] = []
    if isinstance(raw_env, dict):
        for key, val in raw_env.items():
            if isinstance(val, dict):
                env_vars.append(
                    EnvVarSpec(
                        name=str(key),
                        description=str(val.get("description") or ""),
                        required=bool(val.get("required", True)),
                        example=str(val.get("example") or val.get("default") or ""),
                        replaced_from=str(val.get("replaced_from") or ""),
                    )
                )
            else:
                env_vars.append(EnvVarSpec(name=str(key), example=str(val or "")))
    elif isinstance(raw_env, list):
        for item in raw_env:
            if isinstance(item, dict) and item.get("name"):
                env_vars.append(
                    EnvVarSpec(
                        name=str(item["name"]),
                        description=str(item.get("description") or ""),
                        required=bool(item.get("required", True)),
                        example=str(item.get("example") or ""),
                        replaced_from=str(item.get("replaced_from") or ""),
                    )
                )
            elif isinstance(item, str):
                env_vars.append(EnvVarSpec(name=item))
    return env_vars


def _parse_dependencies(raw_deps: Any) -> list[str]:
    if isinstance(raw_deps, dict):
        return [str(k) for k in raw_deps.keys()]
    if isinstance(raw_deps, list):
        return [str(item) for item in raw_deps]
    return []


def _is_proprietary_package(dep: str) -> bool:
    low = dep.lower()
    return any(low.startswith(prefix) or prefix.strip("@-/") in low for prefix in PROPRIETARY_PACKAGE_PREFIXES)


def _scan_directory_project(root: Path, platform: str) -> SourceProject:
    """Fallback directory scanner when no explicit builder manifest JSON exists."""
    name = root.name.replace("-", " ").replace("_", " ").title() or "Migrated AI App"
    slug = slugify(root.name)
    raw_deps: list[str] = []
    proprietary_sdks: list[str] = []
    env_vars: list[EnvVarSpec] = []
    pages: list[PageSpec] = []

    pkg_path = root / "package.json"
    if pkg_path.is_file():
        try:
            pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
            if pkg.get("name"):
                name = str(pkg["name"])
                slug = slugify(name)
            for section in ("dependencies", "devDependencies"):
                deps = pkg.get(section)
                if isinstance(deps, dict):
                    for dep in deps.keys():
                        raw_deps.append(str(dep))
                        if _is_proprietary_package(str(dep)) and str(dep) not in proprietary_sdks:
                            proprietary_sdks.append(str(dep))
        except (OSError, json.JSONDecodeError):
            pass

    for env_candidate in (".env.example", ".env.local", ".env"):
        env_file = root / env_candidate
        if env_file.is_file():
            for line in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
                stripped = line.strip()
                if not stripped or stripped.startswith("#") or "=" not in stripped:
                    continue
                key = stripped.split("=", 1)[0].strip()
                if key and all(e.name != key for e in env_vars):
                    env_vars.append(EnvVarSpec(name=key, description=f"Imported from {env_candidate}"))

    # Discover page files in common React/Next layouts
    for pages_dir_rel in ("src/pages", "src/app", "app", "pages"):
        pages_dir = root / pages_dir_rel
        if pages_dir.is_dir():
            for f in sorted(pages_dir.rglob("*")):
                if f.is_file() and f.suffix in (".tsx", ".jsx", ".ts", ".js"):
                    if f.stem.startswith("_") or f.stem in ("layout", "globals"):
                        continue
                    rel = f.relative_to(pages_dir)
                    route = "/" if rel.stem in ("index", "page") and len(rel.parts) == 1 else "/" + "/".join(
                        p for p in rel.with_suffix("").parts if p not in ("index", "page")
                    )
                    if all(p.route != route for p in pages):
                        pages.append(
                            PageSpec(
                                route=route,
                                title=route.strip("/").replace("-", " ").title() or "Home",
                                description=f"Discovered from {pages_dir_rel}/{rel.as_posix()}",
                            )
                        )

    if not pages:
        pages.append(
            PageSpec(
                route="/",
                title=name,
                description="Default root page synthesized during directory scan.",
                components=["OverviewCard"],
            )
        )

    return SourceProject(
        name=name,
        slug=slug,
        platform=platform,
        description=f"Directory scan migration from {root.name}",
        models=[
            ModelSpec(
                name="AppItem",
                source_table="app_items",
                description="Default entity scaffolded for directory-based migration.",
                fields=[
                    FieldSpec(name="id", field_type="string", required=True),
                    FieldSpec(name="title", field_type="string", required=True),
                    FieldSpec(name="status", field_type="string", required=False, default="active"),
                ],
            )
        ],
        endpoints=[
            EndpointSpec(
                method="GET",
                path="/api/items",
                summary="List migrated items",
                response_model="AppItem",
            ),
            EndpointSpec(
                method="POST",
                path="/api/items",
                summary="Create migrated item",
                request_model="AppItem",
                response_model="AppItem",
            ),
        ],
        pages=pages,
        env_vars=env_vars,
        raw_dependencies=raw_deps,
        proprietary_sdks=proprietary_sdks,
        source_path=str(root),
    )


def create_sample_manifest(platform: str = "anything") -> dict[str, Any]:
    """Build a realistic sample proprietary AI app-builder manifest for testing."""
    if platform not in ("anything", "lovable", "bolt", "generic"):
        platform = "anything"

    sdk_map = {
        "anything": "@anything-ai/sdk",
        "lovable": "@lovable/cloud-sdk",
        "bolt": "@bolt/webcontainer-runtime",
        "generic": "proprietary-builder-sdk",
    }
    prefix = platform.upper()

    return {
        "platform": platform,
        "name": "SupportPulse AI CRM",
        "slug": "supportpulse-ai-crm",
        "version": "1.2.0",
        "description": "Customer triage and AI ticket routing app built on a closed AI builder.",
        "dependencies": {
            "react": "^19.0.0",
            "next": "^15.0.0",
            sdk_map[platform]: "^2.4.1",
        },
        "auth": {
            "provider": f"{platform}.auth.hosted",
            "session_mode": "managed_cookie",
        },
        "env": {
            f"{prefix}_PROJECT_KEY": {
                "description": "Closed platform project identifier",
                "required": True,
                "example": "proj_live_demo_123",
            },
            "OPENAI_API_KEY": {
                "description": "LLM inference key for ticket classification",
                "required": True,
                "example": "sk-your-key-here",
            },
        },
        "models": [
            {
                "name": "Ticket",
                "table": "tickets",
                "description": "Customer support ticket triaged by AI.",
                "fields": [
                    {"name": "id", "type": "string", "required": True},
                    {"name": "customer_email", "type": "string", "required": True},
                    {"name": "subject", "type": "string", "required": True},
                    {"name": "priority", "type": "string", "required": True, "default": "medium"},
                    {"name": "resolved", "type": "boolean", "required": True, "default": False},
                ],
            },
            {
                "name": "TriageRule",
                "table": "triage_rules",
                "description": "Routing rules for incoming support requests.",
                "fields": [
                    {"name": "id", "type": "string", "required": True},
                    {"name": "keyword", "type": "string", "required": True},
                    {"name": "assignee_team", "type": "string", "required": True},
                ],
            },
        ],
        "endpoints": [
            {
                "method": "GET",
                "path": "/api/tickets",
                "summary": "List all customer support tickets",
                "response_model": "Ticket",
                "auth_required": True,
                "binding": f"{platform}.db.query('tickets')",
            },
            {
                "method": "POST",
                "path": "/api/tickets",
                "summary": "Create and auto-triage a support ticket",
                "request_model": "Ticket",
                "response_model": "Ticket",
                "auth_required": True,
                "binding": f"{platform}.ai.classifyAndInsert('tickets')",
            },
            {
                "method": "GET",
                "path": "/api/rules",
                "summary": "List active triage rules",
                "response_model": "TriageRule",
                "auth_required": False,
                "binding": f"{platform}.db.query('triage_rules')",
            },
        ],
        "pages": [
            {
                "route": "/",
                "title": "Triage Overview",
                "description": "Live support queue and SLA metrics.",
                "components": ["QueueSummary", "TicketTable"],
                "auth_required": False,
                "data_bindings": ["/api/tickets"],
            },
            {
                "route": "/rules",
                "title": "Routing Rules",
                "description": "Manage keyword-to-team escalation rules.",
                "components": ["RuleEditor", "RuleList"],
                "auth_required": True,
                "data_bindings": ["/api/rules"],
            },
        ],
    }
