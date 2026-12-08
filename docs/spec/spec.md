# ai-portfolio — Portfolio Specification

## Overview

**ai-portfolio** is a monorepo of independent, production-grade AI
engineering projects. Each project is self-contained — its own spec,
dependencies, Makefile, tests, and docs — and runnable by a reviewer with
**zero paid accounts** via documented offline fallbacks.

## Repository Structure

```
ai-portfolio/
  LICENSE                      # Proprietary, covers the whole repo
  README.md                    # portfolio index
  docs/spec/                   # portfolio-level spec + plan (this file)
  projects/
    <project>/                 # one directory per project, self-contained
      README.md
      docs/spec/spec.md        # project specification
      docs/spec/development-plan.md
      Makefile                 # setup / demo / test / eval ...
      pyproject.toml (or equivalent)
      src/  tests/  data/
```

## Projects

| Project | Status | Summary |
|---|---|---|
| [persona-twin](../../projects/persona-twin/) | v0.14.1 | RAG digital twins of synthetic personas: chunking, embeddings, rerank, layered eval, streaming chat, observability. |
| [tanglement-showcase](../../projects/tanglement-showcase/) | showcase | P2P multi-provider LLM routing network: technical spec, Next.js teaser, Go sample (proprietary snapshot). |
| [pii-redactor](../../projects/pii-redactor/) | v0.1.0 | PII detection and redaction: regex plus checksum core, optional LLM NER. |
| [evalkit](../../projects/evalkit/) | v0.1.0 | Offline-first LLM evaluation toolkit with LLM judge and regression gate. |
| [doc-extract](../../projects/doc-extract/) | v0.1.0 | Schema-driven document extraction with per-field provenance and LLM fill. |
| [agent-sandbox](../../projects/agent-sandbox/) | v0.1.0 | ReAct agent over safe deterministic tools, rule or LLM planner, with trace UI. |
| [promptguard](../../projects/promptguard/) | v0.1.0 | LLM firewall: prompt-injection, secret and PII scanning with an LLM classifier. |
| [synth-data](../../projects/synth-data/) | v0.1.0 | Deterministic, PII-free synthetic data generation with optional LLM fields. |
| [forecast](../../projects/forecast/) | v0.2.0 | Classic-ML time-series forecasting and anomaly detection (no-LLM core). |
| [multimodal-ocr](../../projects/multimodal-ocr/) | v0.1.0 | OCR to PII detection to box-level redaction, with LLM NER. |
| [reconcile](../../projects/reconcile/) | v0.1.0 | Line-item reconciliation: extract, diff against baseline and market, recoverable dollars, review queue. |
| [llm-gateway](../../projects/llm-gateway/) | v0.1.0 | Provider-agnostic LLM gateway: firewall, PII/secret redaction, routing, tamper-evident audit. |
| [slo-kit](../../projects/slo-kit/) | v0.1.0 | Instrumented SRE reference: RED metrics, SLOs and error budgets, traces, incident-burn demo. |
| [field-vault](../../projects/field-vault/) | v0.1.0 | Field-level de-identification, least-privilege access and tamper-evident audit for regulated records. |
| [rtc-guard](../../projects/rtc-guard/) | v0.1.0 | Scoped WebRTC access tokens, adversarial test suite and AV-pipeline threat model. |
| [rate-atlas](../../projects/rate-atlas/) | v0.1.0 | Normalizes inconsistent price-transparency files into one model; compares negotiated rates across payers. |
| [attack-surface](../../projects/attack-surface/) | v0.1.0 | CT-log enumeration, service fingerprinting and a control-mapped exposure report. |
| [txn-ledger](../../projects/txn-ledger/) | v0.1.0 | High-volume contributions store: partitioned schema, query-plan tuning, rollups, load test. |
| [agent-factory](../../projects/agent-factory/) | v0.1.0 | Builds a tool-using agent from a declarative spec; LLM or rule planner. |
| [trueline](../../projects/trueline/) | v0.1.0 | Invoice line-item verification: LLM extract, math checked in code, reconcile against PO and catalog (Next.js, Convex, Clerk). |
| [postureline](../../projects/postureline/) | v0.1.0 | Security posture and compliance: warehouse masking-policy scan plus internet-exposure scan with control crosswalk. |
| [relaytoken](../../projects/relaytoken/) | Go | Scoped WebRTC room access tokens with an adversarial breaker suite and LLM grant-risk linter. |
| [cycleledger](../../projects/cycleledger/) | Rails | Contributions data layer on Postgres: cycle partitioning, rollups, EXPLAIN artifacts, NL-to-SQL behind a read-only guard. |
| [quorum](../../projects/quorum/) | v0.1.0 | Vendor-neutral multi-agent orchestrator: workflow DAG, parallel fan-out, PII redaction and audit in the engine. |
| [burnrate](../../projects/burnrate/) | v0.1.0 | Instrumented Flask SRE service: RED metrics, multi-window SLO burn rate, smoke-gated rollback. |
| [baseplate](../../projects/baseplate/) | v0.1.0 | Platform paved road: Terraform/EKS/RDS, Argo CD, golden CI, LLM service scaffolder. |
| [arbiter](../../projects/arbiter/) | v0.1.0 | OpenAI-compatible LLM gateway and cost/quality router driven by measured shadow-judged quality. |
| [vigil](../../projects/vigil/) | v0.1.0 | Observability and SOC monitor for the whole portfolio: uptime, control-mapped findings, alerting. |
| [counsel](../../projects/counsel/) | v0.1.0 | Grounded, trust-gated personal-finance copilot: code decides every number, the LLM only narrates. |
| [rag-lab](../../projects/rag-lab/) | v0.1.0 | RAG experiment bench: measures retrieval quality (hit@k, MRR, nDCG, context precision) over chunker, embedder, retrieval and reranker grids on a synthetic corpus; offline, deterministic, optional LLM judge. |
| [llm-trace](../../projects/llm-trace/) | v0.1.0 | LLM observability: OpenTelemetry GenAI spans, token and cost per span, prompt v1/v2 comparison, p50/p95 latency; offline and deterministic. |
| [agent-evals](../../projects/agent-evals/) | v0.1.0 | Agent trajectory evaluation bench: task success, trajectory quality vs a gold path, cost, latency and pass^k across planner, step-budget and tool-description configs; offline, seeded, optional real model. |

> **Showcase exception.** `tanglement-showcase` is a *work showcase* (design
> docs, a demo site, and a code sample), not a runnable reference project. It is
> **proprietary, all-rights-reserved** (its own LICENSE) and is exempt from the
> proprietary license and from CONV-1/CONV-3 below. CONV-2 (no secrets) still applies —
> it was sanitized for public release.

## Shared Conventions (all projects)

### CONV-1: Zero-cost reviewability
Every project runs end to end (`./run.sh setup && ./run.sh demo && ./run.sh test`) on a
fresh clone with no `.env` and no paid accounts. External services
(databases, LLM providers, caches) activate only when their environment
variables are present.

### CONV-2: No secrets, ever
- Keys/URIs via environment variables from a gitignored `.env`; each
  project commits a placeholder `.env.example` only
- Staged diffs are scanned for secret-shaped strings before every commit;
  a hit blocks the commit

### CONV-3: Synthetic data only
All fixture/persona/document data is fictional and authored for this
repository. No scraped content, no real-person data, no PII in fixtures.

### CONV-4: Engineering hygiene
- Python 3.11+, type hints, `ruff` clean, pinned lean dependencies
- Commit style: `(task) description`, one coherent unit per commit
- Project plans tracked as checkboxes in each project's
  `docs/spec/development-plan.md`

### CONV-5: Live smoke/regression net (local **and** remote)
Every runnable project ships `tests/test_live_smoke.py` — a smoke + regression
suite that hits the service over **real HTTP**, so the same assertions cover a
locally-started server *and* a deployed instance. It is the deployment
regression net: run it after every ship to prove the live contract still holds.

- **Local:** `./run.sh smoke` starts the app, waits for `/health`, runs the
  suite, and tears the server down.
- **Remote:** `./run.sh smoke --url https://<deployment>` runs the *same* suite
  against a deployment (no local server).
- **Opt-in & offline-safe:** the module is gated by `<PKG>_LIVE=1` (e.g.
  `PII_REDACTOR_LIVE`), so the default `./run.sh test` stays fast and
  network-free; the target is set via `<PKG>_BASE_URL`.
- Assertions are **structural/deterministic** — forced offline (`use_llm=false`,
  fixed `seed`, exact-match metrics) so they hold regardless of LLM/embedder
  backend, and they pin the cardinal invariants (e.g. a redactor never echoes a
  redacted value; tenant isolation in retrieval).
