# ai-portfolio — Portfolio Development Plan

Portfolio-level tracking only. Each project carries its own checkboxed plan at
`projects/<name>/docs/spec/development-plan.md`.

**Legend:** `[x]` completed · `[>]` in progress · `[ ]` pending

## Repository

- [x] Proprietary LICENSE, .gitignore, monorepo layout (`projects/` per project)
- [x] Portfolio spec and root README index
- [x] Per-project CI (`projects-ci.yml`) and live smoke suites (CONV-5)
- [x] Render deploys for every web demo; `scripts/live-urls.json` is the URL source of truth
- [x] `scripts/postdeploy-check.py` verifies the live contract after each deploy

## Projects (29)

- [persona-twin](../../projects/persona-twin/) (v0.14.1, live demo on Render): RAG digital twins of synthetic personas: chunking, embeddings, rerank, layered eval, streaming chat, observability.
- [tanglement-showcase](../../projects/tanglement-showcase/) (showcase, showcase only): P2P multi-provider LLM routing network: technical spec, Next.js teaser, Go sample (proprietary snapshot).
- [pii-redactor](../../projects/pii-redactor/) (v0.1.0, live demo on Render): PII detection and redaction: regex plus checksum core, optional LLM NER.
- [evalkit](../../projects/evalkit/) (v0.1.0, live demo on Render): Offline-first LLM evaluation toolkit with LLM judge and regression gate.
- [doc-extract](../../projects/doc-extract/) (v0.1.0, live demo on Render): Schema-driven document extraction with per-field provenance and LLM fill.
- [agent-sandbox](../../projects/agent-sandbox/) (v0.1.0, live demo on Render): ReAct agent over safe deterministic tools, rule or LLM planner, with trace UI.
- [promptguard](../../projects/promptguard/) (v0.1.0, live demo on Render): LLM firewall: prompt-injection, secret and PII scanning with an LLM classifier.
- [synth-data](../../projects/synth-data/) (v0.1.0, live demo on Render): Deterministic, PII-free synthetic data generation with optional LLM fields.
- [forecast](../../projects/forecast/) (v0.2.0, live demo on Render): Classic-ML time-series forecasting and anomaly detection (no-LLM core).
- [multimodal-ocr](../../projects/multimodal-ocr/) (v0.1.0, live demo on Render): OCR to PII detection to box-level redaction, with LLM NER.
- [reconcile](../../projects/reconcile/) (v0.1.0, live demo on Render): Line-item reconciliation: extract, diff against baseline and market, recoverable dollars, review queue.
- [llm-gateway](../../projects/llm-gateway/) (v0.1.0, live demo on Render): Provider-agnostic LLM gateway: firewall, PII/secret redaction, routing, tamper-evident audit.
- [slo-kit](../../projects/slo-kit/) (v0.1.0, live demo on Render): Instrumented SRE reference: RED metrics, SLOs and error budgets, traces, incident-burn demo.
- [field-vault](../../projects/field-vault/) (v0.1.0, live demo on Render): Field-level de-identification, least-privilege access and tamper-evident audit for regulated records.
- [rtc-guard](../../projects/rtc-guard/) (v0.1.0, live demo on Render): Scoped WebRTC access tokens, adversarial test suite and AV-pipeline threat model.
- [rate-atlas](../../projects/rate-atlas/) (v0.1.0, live demo on Render): Normalizes inconsistent price-transparency files into one model; compares negotiated rates across payers.
- [attack-surface](../../projects/attack-surface/) (v0.1.0, live demo on Render): CT-log enumeration, service fingerprinting and a control-mapped exposure report.
- [txn-ledger](../../projects/txn-ledger/) (v0.1.0, live demo on Render): High-volume contributions store: partitioned schema, query-plan tuning, rollups, load test.
- [agent-factory](../../projects/agent-factory/) (v0.1.0, live demo on Render): Builds a tool-using agent from a declarative spec; LLM or rule planner.
- [trueline](../../projects/trueline/) (v0.1.0, live demo on Render): Invoice line-item verification: LLM extract, math checked in code, reconcile against PO and catalog (Next.js, Convex, Clerk).
- [postureline](../../projects/postureline/) (v0.1.0, live demo on Render): Security posture and compliance: warehouse masking-policy scan plus internet-exposure scan with control crosswalk.
- [relaytoken](../../projects/relaytoken/) (Go, live demo on Render): Scoped WebRTC room access tokens with an adversarial breaker suite and LLM grant-risk linter.
- [cycleledger](../../projects/cycleledger/) (Rails, live demo on Render): Contributions data layer on Postgres: cycle partitioning, rollups, EXPLAIN artifacts, NL-to-SQL behind a read-only guard.
- [quorum](../../projects/quorum/) (v0.1.0, live demo on Render): Vendor-neutral multi-agent orchestrator: workflow DAG, parallel fan-out, PII redaction and audit in the engine.
- [burnrate](../../projects/burnrate/) (v0.1.0, live demo on Render): Instrumented Flask SRE service: RED metrics, multi-window SLO burn rate, smoke-gated rollback.
- [baseplate](../../projects/baseplate/) (v0.1.0, live demo on Render): Platform paved road: Terraform/EKS/RDS, Argo CD, golden CI, LLM service scaffolder.
- [arbiter](../../projects/arbiter/) (v0.1.0, live demo on Render): OpenAI-compatible LLM gateway and cost/quality router driven by measured shadow-judged quality.
- [vigil](../../projects/vigil/) (v0.1.0, live demo on Render): Observability and SOC monitor for the whole portfolio: uptime, control-mapped findings, alerting.
- [counsel](../../projects/counsel/) (v0.1.0, live demo on Render): Grounded, trust-gated personal-finance copilot: code decides every number, the LLM only narrates.

Every project follows the same shape: a deterministic, trust-critical core with the
LLM confined to a narrow sub-step, routed local Ollama, then paid, then free, then
deterministic offline, so each demo runs with zero keys.

## Next

- [ ] Wire vigil auth and alerting providers (OAuth, SMTP) once credentials exist
- [ ] Per-project items live in each project's development plan and in [ROADMAP.md](../../ROADMAP.md)
