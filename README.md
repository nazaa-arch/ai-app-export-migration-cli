# AI App Export & Anti-Lock-In Migration CLI

[![CI](https://github.com/nazaa-arch/ai-app-export-migration-cli/actions/workflows/ci.yml/badge.svg)](https://github.com/nazaa-arch/ai-app-export-migration-cli/actions/workflows/ci.yml) ![Update](https://img.shields.io/badge/label-update%20%7C%202026--12--19-2ea44f) ![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)

**Escape closed AI app builders before they shut down or lock in your codebase.**

`ai-app-export-migration-cli` is a zero-dependency Python CLI and companion TypeScript/Next.js Migration Inspector that converts proprietary AI app-builder exports (such as Anything, Lovable, Bolt, or generic JSON/directory bundles) into a clean, self-hosted, vendor-neutral **Next.js (App Router + TypeScript) + FastAPI (Python)** repository.

> Inspired by lessons from the abrupt shutdown of closed AI builder platforms like Anything — keeping your data schemas, API contracts, routes, and frontend portable ensures your product never dies with a vendor.

---

## Key Features

- **Platform Auto-Detection & Normalization (`adapters.py`)**
  - Parses JSON project manifests (`anything.json`, `lovable.json`, `bolt.json`, `manifest.json`) or scans raw exported directories (`package.json`, `.env`, `src/pages/`, `src/app/`).
  - Normalizes pages, components, data models, endpoints, dependencies, and environment variables into a canonical intermediate representation (`SourceProject`).
- **Vendor Lock-In Audit & Portability Scoring (`analyzer.py`)**
  - Detects closed SDK dependencies (`@anything-ai/*`, `@lovable/*`, `base44-*`, `@replit/*`), proprietary DB/Auth/AI bindings (`anything.db.*`, `anything.auth.*`, `anything.ai.*`), and vendor-locked env vars (`ANYTHING_PROJECT_KEY`, `REPLIT_DB_URL`).
  - Produces a deterministic portability score (`0–100`) and classifies every finding as `auto-migrated`, `shimmed`, or `manual-review`.
- **Portable Next.js + FastAPI Repository Generator (`generators.py`)**
  - Generates a ready-to-run monorepo containing:
    - `backend/` — FastAPI + Pydantic v2 schemas, thread-safe in-memory/JSON store, CORS config, `/health`, and typed routes.
    - `frontend/` — Next.js App Router + TypeScript interfaces, typed `fetch` API client, layout, and scaffolded pages for every route.
    - `.env.example`, `docker-compose.yml`, `MIGRATION_REPORT.md`, and `migration-report.json`.
  - Supports `--dry-run` and safe `--overwrite` guards.
- **Anti-Leak Verifier (`verifier.py`)**
  - Audits an exported repository to confirm all required Next.js + FastAPI files exist and no proprietary SDK tokens leaked into generated source code.
- **TypeScript / Next.js Migration Inspector UI (`src/app/page.tsx`, `src/lib/migrator.ts`)**
  - Companion browser dashboard mirroring the manifest analyzer and code previewer.

---

## Architecture

```text
Proprietary AI Builder Export (JSON manifest or workspace directory)
        │
        ▼
  ai_app_exporter.adapters      ──▶ Canonical IR (SourceProject)
        │
        ▼
  ai_app_exporter.analyzer      ──▶ Lock-In Findings & Portability Score (MigrationReport)
        │
        ▼
  ai_app_exporter.generators    ──▶ Portable Target Repo:
        │                             ├── frontend/ (Next.js App Router + TS)
        │                             ├── backend/  (FastAPI + Pydantic v2)
        │                             ├── docker-compose.yml & .env.example
        │                             └── MIGRATION_REPORT.md
        ▼
  ai_app_exporter.verifier      ──▶ Structural & Zero-Proprietary-Leak Check
```

---

## Repository Layout

```text
ai-app-export-migration-cli/
├── ai_app_exporter/            # Zero-dependency Python stdlib package
│   ├── __init__.py
│   ├── __main__.py             # python -m ai_app_exporter entrypoint
│   ├── models.py               # Canonical IR & report dataclasses
│   ├── adapters.py             # Platform detection, manifest & directory parsers
│   ├── analyzer.py             # Lock-in scanner & portability scorer
│   ├── generators.py           # Next.js + FastAPI code generator
│   ├── verifier.py             # Exported repository verifier
│   └── cli.py                  # CLI subcommands (inspect, export, init-sample, verify)
├── src/                        # Companion TypeScript / Next.js Inspector UI
│   ├── app/
│   │   ├── globals.css
│   │   ├── layout.tsx
│   │   └── page.tsx
│   └── lib/
│       ├── types.ts
│       └── migrator.ts
├── examples/
│   └── sample-anything-app.json
├── tests/                      # Python unittest suite
│   ├── test_adapters.py
│   ├── test_analyzer_and_verifier.py
│   ├── test_cli.py
│   └── test_generators.py
├── pyproject.toml
├── package.json
├── tsconfig.json
├── .gitignore
└── LICENSE
```

---

## Installation & Quick Start

### Python CLI (Zero External Dependencies)

Requires **Python 3.10+**. No `pip install` is required to run the CLI or tests.

```bash
# Optional editable install for the `ai-app-export` command:
pip install -e .

# Or run directly with Python:
python -m ai_app_exporter --help
```

### Concrete Usage Examples

1. **Generate a sample proprietary manifest (or use the included example):**

   ```bash
   python -m ai_app_exporter init-sample my-anything-app.json --platform anything
   ```

2. **Inspect vendor lock-in before migrating:**

   ```bash
   python -m ai_app_exporter inspect examples/sample-anything-app.json
   ```

   Example output:

   ```text
   Project: SupportPulse AI CRM (anything)
   Models: 2 | Endpoints: 3 | Pages: 2
   Portability Score: 80/100
   Findings: 6 (4 auto-migrated, 2 shimmed, 0 manual review)
     - [auto-migrated] @anything-ai/sdk -> Typed Next.js fetch client (`src/lib/api-client.ts`) + FastAPI router
     - [shimmed] anything.auth.hosted -> Standard FastAPI JWT/OAuth2 + Next.js fetch client
     - [auto-migrated] anything.db.query('tickets') -> FastAPI SQLite/SQLAlchemy store
     - [shimmed] anything.ai.classifyAndInsert('tickets') -> OpenAI-compatible / LiteLLM client via OPENAI_API_KEY
     - [auto-migrated] anything.db.query('triage_rules') -> FastAPI SQLite/SQLAlchemy store
     - [auto-migrated] ANYTHING_PROJECT_KEY -> DATABASE_URL
   ```

3. **Dry-run an export (preview generated files without touching disk):**

   ```bash
   python -m ai_app_exporter export examples/sample-anything-app.json --out ./ejected-app --dry-run
   ```

4. **Export into a portable Next.js + FastAPI repository:**

   ```bash
   python -m ai_app_exporter export examples/sample-anything-app.json --out ./ejected-app
   ```

5. **Verify the exported repository contains zero leaked proprietary SDKs:**

   ```bash
   python -m ai_app_exporter verify ./ejected-app
   ```

### Companion Next.js Migration Inspector UI

```bash
npm install
npm run dev
```

Open `http://localhost:3000` to paste any builder manifest JSON, inspect lock-in findings, and preview generated Pydantic/TypeScript contracts live in your browser.

---

## Running Tests

```bash
python -m unittest discover -s tests -v
```

---

## License

MIT License — Copyright (c) 2026 Muhammad Naza Firmansyah. See [LICENSE](LICENSE).
