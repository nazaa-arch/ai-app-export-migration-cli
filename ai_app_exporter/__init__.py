"""AI App Export & Anti-Lock-In Migration CLI."""

from .adapters import create_sample_manifest, detect_platform, load_project
from .analyzer import analyze_project
from .generators import export_project
from .models import (
    EndpointSpec,
    EnvVarSpec,
    ExportResult,
    FieldSpec,
    LockInFinding,
    MigrationReport,
    ModelSpec,
    PageSpec,
    SourceProject,
    VerificationResult,
)
from .verifier import verify_exported_repo

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "EndpointSpec",
    "EnvVarSpec",
    "ExportResult",
    "FieldSpec",
    "LockInFinding",
    "MigrationReport",
    "ModelSpec",
    "PageSpec",
    "SourceProject",
    "VerificationResult",
    "analyze_project",
    "create_sample_manifest",
    "detect_platform",
    "export_project",
    "load_project",
    "verify_exported_repo",
]
