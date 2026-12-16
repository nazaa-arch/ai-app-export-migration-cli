"use client";

import { useState } from "react";
import {
  SAMPLE_ANYTHING_MANIFEST,
  analyzeAndPreviewManifest,
} from "../lib/migrator";
import type { MigrationPreview, RawBuilderManifest } from "../lib/types";

const INITIAL_JSON = JSON.stringify(SAMPLE_ANYTHING_MANIFEST, null, 2);

export default function MigrationDashboardPage() {
  const [manifestText, setManifestText] = useState<string>(INITIAL_JSON);
  const [errorMessage, setErrorMessage] = useState<string>("");
  const [statusMessage, setStatusMessage] = useState<string>(
    "Loaded sample Anything app manifest."
  );
  const [preview, setPreview] = useState<MigrationPreview>(() =>
    analyzeAndPreviewManifest(SAMPLE_ANYTHING_MANIFEST)
  );

  function handleAnalyze(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    try {
      const parsed = JSON.parse(manifestText) as RawBuilderManifest;
      if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
        setErrorMessage("Manifest root must be a JSON object.");
        return;
      }
      const nextPreview = analyzeAndPreviewManifest(parsed);
      setPreview(nextPreview);
      setErrorMessage("");
      setStatusMessage(
        `Analyzed ${nextPreview.projectName} (${nextPreview.sourcePlatform}) — Portability score ${nextPreview.portabilityScore}/100.`
      );
    } catch (err) {
      const message = err instanceof Error ? err.message : "Invalid JSON syntax.";
      setErrorMessage(`Could not parse manifest JSON: ${message}`);
    }
  }

  function handleResetSample() {
    setManifestText(INITIAL_JSON);
    setErrorMessage("");
    const nextPreview = analyzeAndPreviewManifest(SAMPLE_ANYTHING_MANIFEST);
    setPreview(nextPreview);
    setStatusMessage("Reset to sample Anything app manifest.");
  }

  return (
    <div className="page-shell">
      <a href="#main-heading" className="skip-link visually-hidden">
        Skip to main content
      </a>

      <header className="site-header">
        <div className="badge-row">
          <span className="badge">Anti-Lock-In CLI Companion</span>
          <span className="badge">Next.js + FastAPI Target</span>
        </div>
        <h1 id="main-heading" tabIndex={-1}>
          AI App Export &amp; Anti-Lock-In Migration Inspector
        </h1>
        <p className="hint">
          Paste an exported manifest from a closed AI app-builder (Anything, Lovable, Bolt, or generic)
          to audit vendor lock-in and preview the portable Next.js + FastAPI code.
        </p>
      </header>

      <main>
        <div className="grid">
          <section className="card" aria-labelledby="manifest-form-heading">
            <h2 id="manifest-form-heading">1. Source Builder Manifest</h2>
            <form onSubmit={handleAnalyze} aria-labelledby="manifest-form-heading">
              <div className="field">
                <label htmlFor="manifest-input">Builder Manifest JSON</label>
                <p id="manifest-help" className="hint">
                  Use <code>python -m ai_app_exporter export &lt;manifest.json&gt; --out ./portable-app</code>{" "}
                  for full repository generation.
                </p>
                <textarea
                  id="manifest-input"
                  name="manifest"
                  value={manifestText}
                  onChange={(e) => {
                    setManifestText(e.target.value);
                    if (errorMessage) setErrorMessage("");
                  }}
                  aria-describedby={
                    errorMessage ? "manifest-help manifest-error" : "manifest-help"
                  }
                  aria-invalid={errorMessage ? "true" : "false"}
                  spellCheck={false}
                />
                {errorMessage ? (
                  <p id="manifest-error" className="error-text" role="alert">
                    {errorMessage}
                  </p>
                ) : null}
              </div>

              <div className="button-row">
                <button type="submit" className="btn-primary">
                  Analyze &amp; Preview Ejection
                </button>
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={handleResetSample}
                >
                  Reset Sample
                </button>
              </div>
            </form>

            <p className="hint" role="status" aria-live="polite" style={{ marginTop: "0.75rem" }}>
              {statusMessage}
            </p>
          </section>

          <section className="card" aria-labelledby="audit-heading">
            <h2 id="audit-heading">2. Vendor Lock-In Audit</h2>

            <div className="kpi-grid">
              <div className="kpi">
                <span className="kpi-label">Project</span>
                <span className="kpi-value">{preview.projectName}</span>
              </div>
              <div className="kpi">
                <span className="kpi-label">Source Platform</span>
                <span className="kpi-value">{preview.sourcePlatform}</span>
              </div>
              <div className="kpi">
                <span className="kpi-label">Portability Score</span>
                <span className="kpi-value">{preview.portabilityScore}/100</span>
              </div>
            </div>

            <table>
              <caption>Detected proprietary bindings &amp; portable replacements</caption>
              <thead>
                <tr>
                  <th scope="col">Status</th>
                  <th scope="col">Source Symbol</th>
                  <th scope="col">Portable Target</th>
                </tr>
              </thead>
              <tbody>
                {preview.findings.length === 0 ? (
                  <tr>
                    <td colSpan={3}>No proprietary lock-in symbols detected.</td>
                  </tr>
                ) : (
                  preview.findings.map((finding, index) => (
                    <tr key={`${finding.sourceSymbol}-${index}`}>
                      <td>{finding.status}</td>
                      <td>
                        <code>{finding.sourceSymbol}</code>
                      </td>
                      <td>{finding.portableTarget}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </section>
        </div>

        <section className="code-grid" aria-label="Generated Code Preview">
          <div className="card">
            <h2>FastAPI Pydantic Schemas (<code>backend/app/schemas.py</code>)</h2>
            <pre>
              <code>{preview.generatedSchemasPy}</code>
            </pre>
          </div>
          <div className="card">
            <h2>Next.js TypeScript Contracts (<code>frontend/src/lib/types.ts</code>)</h2>
            <pre>
              <code>{preview.generatedTypesTs}</code>
            </pre>
          </div>
          <div className="card">
            <h2>FastAPI Router Stub (<code>backend/app/routes.py</code>)</h2>
            <pre>
              <code>{preview.generatedRoutesPy}</code>
            </pre>
          </div>
          <div className="card">
            <h2>Next.js Fetch Client (<code>frontend/src/lib/api-client.ts</code>)</h2>
            <pre>
              <code>{preview.generatedApiClientTs}</code>
            </pre>
          </div>
        </section>
      </main>
    </div>
  );
}
