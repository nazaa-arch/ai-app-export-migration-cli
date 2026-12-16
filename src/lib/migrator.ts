import type {
  BuilderPlatform,
  LockInFinding,
  MigrationPreview,
  ModelSpec,
  RawBuilderManifest,
} from "./types";

const PROPRIETARY_PACKAGES = [
  "@anything-ai/",
  "anything-",
  "@lovable/",
  "lovable-",
  "base44-",
  "@base44/",
  "@replit/",
];

const ENV_REPLACEMENTS: Record<string, { target: string; note: string }> = {
  ANYTHING_PROJECT_KEY: {
    target: "DATABASE_URL",
    note: "Replace closed platform store with standard PostgreSQL/SQLite URL",
  },
  ANYTHING_API_KEY: {
    target: "JWT_SECRET_KEY",
    note: "Replace proprietary token with local JWT secret",
  },
  ANYTHING_CLOUD_URL: {
    target: "NEXT_PUBLIC_API_URL",
    note: "Point frontend directly to self-hosted FastAPI URL",
  },
  LOVABLE_API_KEY: {
    target: "NEXT_PUBLIC_API_URL",
    note: "Replace Lovable Cloud key with self-hosted FastAPI endpoint",
  },
  REPLIT_DB_URL: {
    target: "DATABASE_URL",
    note: "Replace Replit KV database URL with portable DATABASE_URL",
  },
};

const PY_TYPES: Record<string, string> = {
  string: "str",
  text: "str",
  email: "str",
  int: "int",
  integer: "int",
  number: "float",
  float: "float",
  bool: "bool",
  boolean: "bool",
  json: "dict[str, Any]",
  object: "dict[str, Any]",
  array: "list[Any]",
};

const TS_TYPES: Record<string, string> = {
  string: "string",
  text: "string",
  email: "string",
  int: "number",
  integer: "number",
  number: "number",
  float: "number",
  bool: "boolean",
  boolean: "boolean",
  json: "Record<string, unknown>",
  object: "Record<string, unknown>",
  array: "unknown[]",
};

export function detectPlatformFromManifest(manifest: RawBuilderManifest): BuilderPlatform {
  if (manifest.platform) return manifest.platform;
  const serialized = JSON.stringify(manifest).toLowerCase();
  if (serialized.includes("anything")) return "anything";
  if (serialized.includes("lovable")) return "lovable";
  if (serialized.includes("bolt")) return "bolt";
  return "generic";
}

export function analyzeAndPreviewManifest(manifest: RawBuilderManifest): MigrationPreview {
  const sourcePlatform = detectPlatformFromManifest(manifest);
  const projectName = manifest.name?.trim() || "Migrated AI App";
  const findings: LockInFinding[] = [];

  for (const dep of Object.keys(manifest.dependencies ?? {})) {
    const low = dep.toLowerCase();
    if (PROPRIETARY_PACKAGES.some((prefix) => low.startsWith(prefix))) {
      findings.push({
        category: "sdk",
        severity: "high",
        sourceSymbol: dep,
        portableTarget: "Next.js fetch client + FastAPI router",
        status: "auto-migrated",
        message: `Replaced closed platform SDK '${dep}' with standard REST contracts.`,
      });
    }
  }

  if (manifest.auth?.provider) {
    findings.push({
      category: "auth",
      severity: "high",
      sourceSymbol: manifest.auth.provider,
      portableTarget: "FastAPI JWT / OAuth2 Bearer middleware",
      status: "shimmed",
      message: `Replaced hosted auth '${manifest.auth.provider}' with portable Bearer auth.`,
    });
  }

  for (const ep of manifest.endpoints ?? []) {
    if (!ep.binding) continue;
    const low = ep.binding.toLowerCase();
    if (low.includes("db.") || low.includes("entities.")) {
      findings.push({
        category: "database",
        severity: "medium",
        sourceSymbol: ep.binding,
        portableTarget: "FastAPI SQLite/SQLAlchemy store",
        status: "auto-migrated",
        message: `${ep.method} ${ep.path} mapped to portable FastAPI data store.`,
      });
    } else if (low.includes("ai.")) {
      findings.push({
        category: "ai-inference",
        severity: "medium",
        sourceSymbol: ep.binding,
        portableTarget: "OpenAI-compatible / LiteLLM client",
        status: "shimmed",
        message: `${ep.method} ${ep.path} shimmed for vendor-neutral LLM calls.`,
      });
    } else {
      findings.push({
        category: "custom-binding",
        severity: "medium",
        sourceSymbol: ep.binding,
        portableTarget: "FastAPI route handler stub",
        status: "manual-review",
        message: `${ep.method} ${ep.path} requires manual verification of '${ep.binding}'.`,
      });
    }
  }

  for (const envName of Object.keys(manifest.env ?? {})) {
    const replacement = ENV_REPLACEMENTS[envName.toUpperCase()];
    if (replacement) {
      findings.push({
        category: "environment",
        severity: "medium",
        sourceSymbol: envName,
        portableTarget: replacement.target,
        status: "auto-migrated",
        message: `${envName} -> ${replacement.target}: ${replacement.note}.`,
      });
    }
  }

  const autoCount = findings.filter((f) => f.status === "auto-migrated").length;
  const shimmedCount = findings.filter((f) => f.status === "shimmed").length;
  const manualCount = findings.filter((f) => f.status === "manual-review").length;
  const portabilityScore = Math.max(
    15,
    Math.min(100, 100 - shimmedCount * 6 - manualCount * 14 - autoCount * 2)
  );

  return {
    projectName,
    sourcePlatform,
    portabilityScore,
    findings,
    generatedSchemasPy: renderPydanticSchemas(manifest.models ?? []),
    generatedTypesTs: renderTypeScriptInterfaces(manifest.models ?? []),
    generatedApiClientTs: renderApiClientPreview(manifest),
    generatedRoutesPy: renderFastApiRoutesPreview(manifest),
  };
}

function renderPydanticSchemas(models: ModelSpec[]): string {
  if (models.length === 0) {
    return "class GenericRecord(BaseModel):\n    id: str\n";
  }
  return models
    .map((m) => {
      const fields = m.fields
        .map((f) => {
          const pyType = PY_TYPES[f.type.toLowerCase()] ?? "Any";
          return f.required === false
            ? `    ${f.name}: ${pyType} | None = None`
            : `    ${f.name}: ${pyType}`;
        })
        .join("\n");
      return `class ${m.name}(BaseModel):\n${fields || "    id: str | None = None"}`;
    })
    .join("\n\n");
}

function renderTypeScriptInterfaces(models: ModelSpec[]): string {
  if (models.length === 0) {
    return "export interface GenericRecord {\n  id: string;\n}\n";
  }
  return models
    .map((m) => {
      const fields = m.fields
        .map((f) => {
          const tsType = TS_TYPES[f.type.toLowerCase()] ?? "unknown";
          const opt = f.required === false ? "?" : "";
          return `  ${f.name}${opt}: ${tsType};`;
        })
        .join("\n");
      return `export interface ${m.name} {\n${fields || "  id?: string;"}\n}`;
    })
    .join("\n\n");
}

function renderApiClientPreview(manifest: RawBuilderManifest): string {
  const endpoints = manifest.endpoints ?? [];
  const helpers = endpoints
    .map((ep, idx) => {
      const fn = `${ep.method.toLowerCase()}_${ep.path.replace(/[^a-zA-Z0-9]+/g, "_").replace(/^_+|_+$/g, "")}_${idx}`;
      return `export async function ${fn}() {\n  return apiRequest("${ep.path}", { method: "${ep.method.toUpperCase()}" });\n}`;
    })
    .join("\n\n");

  return `const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";\n\n${helpers}`;
}

function renderFastApiRoutesPreview(manifest: RawBuilderManifest): string {
  const endpoints = manifest.endpoints ?? [];
  return endpoints
    .map((ep, idx) => {
      const method = ep.method.toLowerCase();
      const fn = `${method}_${ep.path.replace(/[^a-zA-Z0-9]+/g, "_").replace(/^_+|_+$/g, "")}_${idx}`;
      return `@router.${method}("${ep.path}")\ndef ${fn}():\n    # Migrated from ${ep.binding ?? "direct route"}\n    return {"status": "ok"}`;
    })
    .join("\n\n");
}

export const SAMPLE_ANYTHING_MANIFEST: RawBuilderManifest = {
  platform: "anything",
  name: "SupportPulse AI CRM",
  slug: "supportpulse-ai-crm",
  version: "1.2.0",
  description: "Customer triage app exported from a closed AI app builder.",
  dependencies: {
    react: "^19.0.0",
    next: "^15.0.0",
    "@anything-ai/sdk": "^2.4.1",
  },
  auth: {
    provider: "anything.auth.hosted",
    session_mode: "managed_cookie",
  },
  env: {
    ANYTHING_PROJECT_KEY: {
      description: "Closed platform project identifier",
      required: true,
      example: "proj_live_demo_123",
    },
    OPENAI_API_KEY: {
      description: "LLM inference key",
      required: true,
      example: "sk-your-key-here",
    },
  },
  models: [
    {
      name: "Ticket",
      table: "tickets",
      fields: [
        { name: "id", type: "string", required: true },
        { name: "customer_email", type: "string", required: true },
        { name: "subject", type: "string", required: true },
        { name: "priority", type: "string", required: true },
        { name: "resolved", type: "boolean", required: true },
      ],
    },
  ],
  endpoints: [
    {
      method: "GET",
      path: "/api/tickets",
      summary: "List customer support tickets",
      response_model: "Ticket",
      auth_required: true,
      binding: "anything.db.query('tickets')",
    },
    {
      method: "POST",
      path: "/api/tickets",
      summary: "Create and auto-triage a support ticket",
      request_model: "Ticket",
      response_model: "Ticket",
      auth_required: true,
      binding: "anything.ai.classifyAndInsert('tickets')",
    },
  ],
  pages: [
    {
      route: "/",
      title: "Triage Overview",
      description: "Live support queue and SLA metrics.",
      components: ["QueueSummary", "TicketTable"],
    },
  ],
};
