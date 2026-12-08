# Roadmap

Forward-looking plan for the portfolio. Per-project detail lives in each
`projects/<name>/docs/spec/development-plan.md`; this file is the cross-cutting
view and the prioritized sequence.

## Status

All 29 projects are live demos on Render (URLs in `scripts/live-urls.json`; see the
[README](README.md) for the full list). persona-twin (0.14.1) and the eight original
services also ship Kubernetes manifests and Argo CD Applications for local cluster use.
tanglement-showcase is a frozen proprietary snapshot.

| Project | Version | Next milestone |
|---|---|---|
| persona-twin | 0.14.1 | 0.15.0: conversation-level eval, tenant isolation, cost/latency panel |
| pii-redactor, evalkit, doc-extract, agent-sandbox, promptguard, synth-data, multimodal-ocr | 0.1.x | 0.2.0 (below) |
| forecast | 0.2.0 | calibrated intervals, CSV upload |

## Cross-cutting initiatives (highest leverage)

1. **Deploy every service** ✅ done: all 29 run on Render; the original nine
   also build to small non-root images with Argo CD manifests in `deploy/argocd`.
2. **Shared-code decision** — `llm.py` is vendored 9×, and PII detectors are
   duplicated across pii-redactor / promptguard / multimodal-ocr. Choose:
   keep vendored (self-containment, current ethos) **or** extract an installable
   `portfolio-llm` / `portfolio-pii` package. Default: keep vendored.
3. **Per-project CI eval gates** — extend the matrix with regression gates where
   meaningful (forecast backtest error, promptguard precision/recall on a labeled
   fixture, evalkit self-eval), mirroring persona-twin's MRR gate.
4. **Polish** — `.env.example` per project, a demo GIF per README, OpenAPI
   client snippets.

## Per-project milestones (v0.2.0)

- **pii-redactor** — IPv6 / DOB / passport+licence patterns; locale flag for intl
  phone/address; batch + streaming endpoint.
- **evalkit** — JSONL dataset loaders + `run.sh eval` CLI; reference-free scorers
  (JSON-validity, refusal-quality); real-embedder option.
- **doc-extract** — list/repeated fields + table extraction; upstream PDF/DOCX→text
  step; more schemas/locales.
- **agent-sandbox** — self-correction loop; more sandboxed tools (stats, JSON-query,
  regex); per-tool token/latency accounting.
- **promptguard** — allow/deny lists + severity tuning via config; entropy-gated
  secret detection; streaming output-token scanning.
- **synth-data** — statistical distributions + inter-column correlations; weighted
  choices + nullable fields; a `synth-data` fixture CLI.
- **forecast** — Holt-Winters + ACF auto-seasonality; rolling-origin backtest +
  interval calibration; CSV/timestamp upload.
- **multimodal-ocr** — real image render/redact with Pillow; layout analysis;
  OCR-token confidence + a redaction review UI.
- **persona-twin (0.15.0)** — conversation-level eval suite; per-tenant persona
  isolation hardening; Grafana cost/latency panel; tool-calling twins (stretch).

## Principles (unchanged)

Self-contained projects, deterministic/offline-first cores, LLM features routed
Ollama-first with a deterministic fallback, synthetic sample data (demos also run
on real data), no secrets,
`run.sh` + ruff + tests green on a fresh clone.
