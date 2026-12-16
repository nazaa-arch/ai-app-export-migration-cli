"""Canonical intermediate representation (IR) models for migration."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class FieldSpec:
    """Represents a field inside a data model."""

    name: str
    field_type: str = "string"
    required: bool = True
    default: Any = None
    description: str = ""


@dataclass(slots=True)
class ModelSpec:
    """Represents a domain entity or database table."""

    name: str
    fields: list[FieldSpec] = field(default_factory=list)
    source_table: str = ""
    description: str = ""


@dataclass(slots=True)
class EndpointSpec:
    """Represents an API route or serverless action in the source project."""

    method: str
    path: str
    summary: str = ""
    request_model: str | None = None
    response_model: str | None = None
    auth_required: bool = False
    proprietary_binding: str | None = None


@dataclass(slots=True)
class PageSpec:
    """Represents a frontend route or screen."""

    route: str
    title: str
    description: str = ""
    components: list[str] = field(default_factory=list)
    auth_required: bool = False
    data_bindings: list[str] = field(default_factory=list)


@dataclass(slots=True)
class EnvVarSpec:
    """Represents a configuration or secret environment variable."""

    name: str
    description: str = ""
    required: bool = True
    example: str = ""
    replaced_from: str = ""


@dataclass(slots=True)
class LockInFinding:
    """Represents a detected proprietary dependency, binding, or pattern."""

    category: str
    severity: str  # "low" | "medium" | "high"
    source_symbol: str
    portable_target: str
    status: str  # "auto-migrated" | "shimmed" | "manual-review"
    message: str
    file_hint: str = ""


@dataclass(slots=True)
class SourceProject:
    """Canonical representation of an AI app-builder project."""

    name: str
    slug: str
    platform: str
    description: str = ""
    version: str = "0.1.0"
    models: list[ModelSpec] = field(default_factory=list)
    endpoints: list[EndpointSpec] = field(default_factory=list)
    pages: list[PageSpec] = field(default_factory=list)
    env_vars: list[EnvVarSpec] = field(default_factory=list)
    raw_dependencies: list[str] = field(default_factory=list)
    proprietary_sdks: list[str] = field(default_factory=list)
    source_path: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class MigrationReport:
    """Summary of vendor lock-in analysis and migration mappings."""

    project_name: str
    source_platform: str
    portability_score: int
    total_findings: int
    auto_migrated_count: int
    shimmed_count: int
    manual_review_count: int
    findings: list[LockInFinding] = field(default_factory=list)
    target_stack: dict[str, str] = field(
        default_factory=lambda: {
            "frontend": "Next.js (App Router, TypeScript)",
            "backend": "FastAPI (Python, Pydantic v2)",
            "runtime": "Docker Compose / Standard Node + Python",
        }
    )
    generated_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class ExportResult:
    """Result returned after generating a portable Next.js + FastAPI repository."""

    output_dir: str
    files_written: list[str]
    report: MigrationReport
    dry_run: bool = False


@dataclass(slots=True)
class VerificationResult:
    """Result of verifying an exported portable repository."""

    repo_dir: str
    passed: bool
    checked_files: int
    missing_paths: list[str] = field(default_factory=list)
    leaked_proprietary_symbols: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
