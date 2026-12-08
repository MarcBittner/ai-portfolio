# ai-portfolio

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![persona-twin CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Live demos: Render](https://img.shields.io/badge/live%20demos-Render-46E3B7?logo=render&logoColor=white)](#live-demos)
[![Projects: 34](https://img.shields.io/badge/projects-34-blueviolet)](#live-demos)

Production-grade AI engineering projects. Each project is self-contained,
source-available (proprietary), and runnable with **zero paid accounts** — offline fallbacks
(in-memory vector store, deterministic mock LLM) are first-class, and real
providers (Ollama, MongoDB Atlas, OpenAI, OpenRouter) switch on via
environment variables. All 34 services run as free
**[live demos on Render](#live-demos)**; persona-twin also ships Kubernetes and
Argo CD manifests for a local cluster. Every web demo shares the same UX spine — a system-aware **dark/light
theme**, an **About / stack** panel, and a vendored multi-provider **LLM router**
(`paid → local Ollama → free → deterministic offline`) whose **local tier runs in
your browser** against your own `localhost` Ollama, so the hosted demos use your
local model without the server ever reaching it.

## Start here

Eight demos that show the core AI-engineering skills. Free host, first load can take ~15 s.

- **[persona-twin](https://persona-twin.demo.tanglement.ai)** — RAG pipeline with a layered eval harness: retrieval, grounding and answer quality scored separately.
- **[arbiter](https://arbiter.demo.tanglement.ai)** — LLM cost/quality routing driven by measured, shadow-judged quality, with caching and savings analytics.
- **[counsel](https://counsel.demo.tanglement.ai)** — Trust-gated LLM agent: code decides every number, citations are validated, actions need human approval.
- **[evalkit](https://evalkit.demo.tanglement.ai)** — LLM evaluation toolkit with an LLM judge and a CI regression gate.
- **[ai-document-review-rubric](https://ai-document-review-rubric.demo.tanglement.ai)** — Rubric reviewer for AI-written design docs, API specs, migration plans and runbooks, calibrated against human labels, with a regression gate.
- **[agent-factory](https://agent-factory.demo.tanglement.ai)** — Declarative tool-using agent builder with guardrails and a swappable planner.
- **[quorum](https://quorum.demo.tanglement.ai)** — Multi-agent workflow DAG with parallel fan-out, PII redaction and tamper-evident audit.
- **[llm-gateway](https://llm-gateway.demo.tanglement.ai)** — LLM gateway with firewall, PII/secret redaction, routing and a tamper-evident audit log.
- **[slo-kit](https://slo-kit.demo.tanglement.ai)** — SRE for AI services: RED metrics, SLOs, error budgets and traces.

## More demos

- [auth-platform-failure-mode-explorer](https://auth-platform-failure-mode-explorer.demo.tanglement.ai) — Failure-mode explorer for an auth and identity platform: injected IdP outage, key rotation, rate-limit storm and failovers with simulated blast radius and error-budget burn, a diagnosis agent with linked evidence, approval-gated mitigations and an agent access policy check.
- [ai-soc-platform-ops](https://ai-soc-platform-ops.demo.tanglement.ai) — Operations agent for an AI security-analyst platform on GKE and AKS: metrics, deploys and Terraform or Pulumi applies, cost and latency per investigation, gated fixes with an audit trail, and an offline eval over seeded incidents.
- [pentest-agent-orchestrator](https://pentest-agent-orchestrator.demo.tanglement.ai) — Autonomous security agent: planner, workers and a verifier on a bundled vulnerable shop, with a scope guard, a kill switch and an eval against seeded ground truth.
- [datacenter-physical-cyber-security-ops](https://datacenter-physical-cyber-security-ops.demo.tanglement.ai) — A security agent reviews one simulated single-tenant data-center site: firewall, remote-management controllers, tunnels, logs, vulnerabilities, intrusion alerts, doors, badges and cameras joined into one timeline, verified, scored against seeded ground truth, with a scope guard, a kill switch and a commissioning checklist.
- [gpu-fabric-network-monitor](https://gpu-fabric-network-monitor.demo.tanglement.ai) — Network monitor for a GPU training fabric: link telemetry turned into lost GPU-hours and an error-budget burn, NetBox-style reconciliation of cabling and firmware, change verification, a cited root cause and approval-gated fixes, with a seeded eval.
- [gateway-appsec-review-agent](https://gateway-appsec-review-agent.demo.tanglement.ai) — AppSec review agent for a Python LLM gateway: static rules, generated authorization tests, a fuzzer and prompt-injection probes, a verifier with negative controls, a CVSS-ranked report with proof-of-concept requests, a scope guard, a kill switch and an eval against seeded ground truth.
- [agent-code-security-control-plane](https://agent-code-security-control-plane.demo.tanglement.ai) — Control plane for coding agents: a hook and an MCP door check every action outside the model, report only vulnerable dependencies the code reaches, replay proofs for insecure code, rewrite it before it lands, keep a hash-chained trail and show the insecure-line rate with and without the controls.
- [pentest-scoping-field-toolkit](https://pentest-scoping-field-toolkit.demo.tanglement.ai) — scoping toolkit for automated-pentest engagements: a customer's description becomes a scope, expectation gaps and a readiness checklist with live probes, then a bounded test run inside that scope; two evals against hand-labelled and seeded ground truth.
- [multi-tenant-platform-security-review](https://multi-tenant-platform-security-review.demo.tanglement.ai) — Security agent for a simulated multi-tenant platform: tenant boundary probes, secrets, images, CI, host and detection checks, a threat model from the service inventory, with a scope guard, a kill switch and an eval against seeded ground truth.
- [authorization-policy-reviewer](https://authorization-policy-reviewer.demo.tanglement.ai) — Reviews a SpiceDB-style authorization schema: each over-broad grant or missing deny is proved with a simulated Check query, every fix is re-proved on a patched copy; read-only scope guard, kill switch, seeded eval.
- [cyber-range-cloud-reliability-planner](https://cyber-range-cloud-reliability-planner.demo.tanglement.ai) — Reliability console for a service that builds short-lived cyber ranges in two clouds: an agent tests six explanations against telemetry with a linked query behind every claim, prices the wasted spend, checks quota and zones before an exercise, and gates every change behind approval; scored against seeded incidents.
- [agentic-coding-rubric-lab](https://agentic-coding-rubric-lab.demo.tanglement.ai) — Rubric and red-team workbench for coding agents: gym-style environment, hidden tests, editable rubric, a reward-hacking detector with measured recall, labelled live model agents, JSONL export.
- [computer-use-desktop-sandbox](https://computer-use-desktop-sandbox.demo.tanglement.ai) — Desktops for computer-use agents with a self-healing agent loop, human takeover, an MCP server and a TypeScript SDK.
- [bom-carbon-footprint-agent](https://bom-carbon-footprint-agent.demo.tanglement.ai) — Messy electronics bill of materials to a product carbon footprint: model-assisted mapping, supplier-data agent, verified narration, offline eval.
- [fastener-catalog-matcher](https://fastener-catalog-matcher.demo.tanglement.ai) — Messy fastener RFQ to a priced quote: code parses and matches SKUs, the model only resolves ambiguous lines, cited ids and numbers are verified, overrides are audited. React, Material UI, Jotai front end.
- [design-to-code-agent](https://design-to-code.demo.tanglement.ai) — An agent edits a React component tree through validated operations; accept or reject each change, undo, audit log, eval.
- [attack-surface](https://attack-surface.demo.tanglement.ai) — CT-log enumeration to a control-mapped exposure report.
- [rtc-guard](https://rtc-guard.demo.tanglement.ai) — Scoped WebRTC access tokens with an adversarial test suite.
- [relaytoken](https://relaytoken.demo.tanglement.ai) — Go service for scoped WebRTC room tokens with a breaker suite.
- [loyalty-ledger-engine-advisor](https://loyalty-ledger-engine-advisor.demo.tanglement.ai) — Append-only points ledger in Go: replay finds 5 seeded faults, blast-radius gate, storage-layout model, checked model explanations, eval.
- [cycleledger](https://cycleledger-jxmr.onrender.com) — Rails and Postgres contributions layer with NL-to-SQL behind a read-only guard.
- [txn-ledger](https://txn-ledger.demo.tanglement.ai) — High-volume ledger: partitioning, query-plan tuning, load test.
- [forecast](https://forecast.demo.tanglement.ai) — Classic-ML forecasting and anomaly detection, no LLM.
- [synth-data](https://synth-data.demo.tanglement.ai) — Deterministic PII-free synthetic data generation.
- [multimodal-ocr](https://multimodal-ocr.demo.tanglement.ai) — OCR to PII detection to box-level redaction.
- [rag-lab](https://rag-lab.demo.tanglement.ai) — RAG experiment bench: labelled corpus, a grid of pipeline choices, and a retrieval-quality leaderboard.
- [mcp-forge](https://mcp-forge.demo.tanglement.ai) — MCP server plus a tool-using agent over four deterministic JSON-schema tools.
- [agent-evals](https://agent-evals.demo.tanglement.ai) — Agent trajectory evaluation: 30 tasks, a 12-config leaderboard, and a per-task diff against the gold path.
- [llm-trace](https://llm-trace.demo.tanglement.ai) — LLM observability: OpenTelemetry GenAI spans, a waterfall, token and cost per span, and v1 vs v2 prompt comparison.
- [llm-trace-eval-poc-kit](https://llm-trace-eval-poc-kit.demo.tanglement.ai) — Pre-sales POC kit for agent traces: calibrated hallucination judge, tool-use and latency evals, failure clusters, a regression gate that names the slice, and a success-criteria sheet.
- [struct-ft](https://struct-ft.demo.tanglement.ai) — Schema-constrained extraction with a validate-and-repair loop, plus a fine-tune dataset builder and before/after eval harness.
- [synthetic-market-research-agents](https://synthetic-market-research-agents.demo.tanglement.ai) — Agents run a small market-research study end to end: panel, interviews, coded answers, market simulation and a report whose figures and citations are verified.
- [case-evidence-search-assistant](https://case-evidence-search-assistant.demo.tanglement.ai) — Cited evidence search over a synthetic case file: every answer quotes its source, missing answers go to a review queue, PII is redacted first, actions land in a hash-chained audit log.
- [patient-trajectory-agent-bench](https://patient-trajectory-agent-bench.demo.tanglement.ai) — Outcome-graded agent environment over simulated patient trajectories: a verifier, a reward-hack detector, a reproducible benchmark and an LLM planner.
- [fde-deployment-tracker](https://deployment-tracker.demo.tanglement.ai) — Customer call notes to a sourced deployment plan, an intake configuration validated against recorded samples, drift flags, delivery-failure diagnosis and playbooks mined across customers.
- [search-api-eval-for-agents](https://search-eval.demo.tanglement.ai) — Search-backend bake-off for agents: a prospect's own questions scored across four retrieval backends on quality, freshness, latency and cost, a trial configuration validated before it is called ready, diagnosis of a broken one, and a cited reference agent.
- [clinical-ai-eval-harness](https://clinical-ai-eval-harness.demo.tanglement.ai) — Independent scoring of triage candidates on synthetic multimodal patient records: doctor-panel credit, de-cuing of leaked answers, an audited grader with a measured error rate, failure clusters and a regression gate that names the slice.
- [agent-harness-bench](https://agent-harness-bench.demo.tanglement.ai) — A workplace agent harness: act, ask or stay quiet, approval gates, injection and tenant checks, crash-safe resume, and a regression gate that blocks a bad prompt.
- [agent-fleet-enterprise-controls](https://agent-fleet-enterprise-controls.demo.tanglement.ai) — Enterprise controls for coding-agent fleets: SSO role mapping, per-action policy, secret redaction, hash-chained audit, kill switch and a model-drafted policy checked by a simulator gate.
- [ai-data-exfiltration-lineage-demo](https://ai-data-exfiltration-lineage-demo.demo.tanglement.ai) — Data lineage for AI usage: follows sensitive data from its source to an AI paste or an agent tool call, decides allow, warn or block (with monitor mode and a pilot scope guard), compares against a content-only control, and scores both on seeded cases.
- [llm-gateway-detection-pipeline](https://llm-gateway-detection-pipeline.demo.tanglement.ai) — Detection and response for an LLM gateway: versioned detections over synthetic gateway, identity, GitHub and CI logs, a runbook per alert, a computed log-coverage report, guarded response, measured precision, recall and time to detect.
- [threat-hunt-hypothesis-agent](https://threat-hunt-hypothesis-agent.demo.tanglement.ai) — Threat-hunting workbench: a hypothesis becomes bounded queries over synthetic endpoint, identity and network logs; benign look-alikes are dismissed with a reason; a confirmed hunt becomes a detection with a measured false-positive rate. Scope guard, kill switch, seeded eval.
- [ai-deployment-platform-slo-desk](https://ai-deployment-platform-slo-desk.demo.tanglement.ai) — SRE desk for a GPU AI platform: SLO tiers and burn-rate rules, a triage agent that cites its evidence and correlates deploys with GPU and node signals, approval-gated fixes, a drafted blameless postmortem, on-call load report and a seeded eval.

All 34 projects are listed in the [table below](#live-demos).

![ai-portfolio UIs](docs/screenshots/hero.png)

## Contents

- [Start here](#start-here)
- [More demos](#more-demos)
- [Live demos](#live-demos)
- [Projects](#projects)
- [Roadmap](#roadmap)
- [Repository conventions](#repository-conventions)
- [License](#license)
- [gpu-cloud-security-iac-baseline](https://gpu-cloud-security-iac-baseline.demo.tanglement.ai) — Security rules as code for one GPU campus: policy tests over Terraform-style resources, a drift report, an agent that turns each finding into a fix pull request behind a blast-radius gate and a named approver, and a pipeline that brings up a new campus and rolls back a bad change.
- [vector-search-poc-benchmarker](https://vector-search-poc-benchmarker.demo.tanglement.ai) — Vector-search pilot benchmarker: a prospect's sample corpus and call notes go in; 24 index designs are measured against exact search for recall, latency and projected cost, and a recommendation is validated by replay before it is called ready. Metadata-drift, wrong-dimension and duplicate defects block the plan, with an eval over 12 corpora.
- [cad-agent-mcp-service](https://cad-agent-mcp-service.demo.tanglement.ai) — MCP server for CAD operations used by AI agents: tools to create, drill, check and quote parts, a job queue that runs untrusted scripts under CPU, memory and time limits, and a hash-chained audit record for every call. Scoped tokens, a 15-attack red-team suite and an 8-brief design eval.
- [mesh-vpn-connectivity-debugger](https://mesh-vpn-connectivity-debugger.demo.tanglement.ai) — Mesh VPN escalation workbench: netcheck and client logs to cause, a validated fix or engineering handoff bundle (policy simulator, goroutine-leak evidence, version matrix).
- [identity-flow-poc-builder](https://identity-flow-poc-builder.demo.tanglement.ai) — identity POC builder: call notes and recorded pilot samples become a sign-in flow, a mock login replay, an agent token-exchange policy and a validated checklist; a broken pilot is diagnosed and fixed, scored by a seeded eval.
- [compliance-integration-poc-assistant](https://compliance-poc.demo.tanglement.ai) — Pre-sales compliance assistant: a prospect stack becomes automatable checks, framework coverage and a validated read-only integration design, with connector failures diagnosed from the call log.

## Live demos

All 34 services run as **free live demos on Render**. The LLM-backed demos route
to **live free models** (OpenRouter free tier) by default, and each lets you switch
**offline / free / paid** from its config panel — and the **local (Ollama) tier runs
in your browser** against your own `localhost:11434`, so the cloud demo can use your
local model (run Ollama with `OLLAMA_ORIGINS` set to the demo origin). The
deterministic SRE/security/data demos have no model by design. In-memory stores, no accounts, no cost. Free instances
sleep after ~15 min idle, so the **first request cold-starts in about 15 s** (a free model
can add a few seconds);
just reload if it stalls. Each **Live** link opens the app's UI — #2
(tanglement-showcase) is a Next.js marketing teaser, #20 (trueline) is a full
Next.js + Convex + Clerk app (sign in to try), and **#21–34 are net-new demos
spanning several stacks** — Go (relaytoken), Ruby on Rails (cycleledger),
Flask (burnrate), and Python (postureline, quorum, baseplate, arbiter, vigil,
counsel, rag-lab, mcp-forge, agent-evals, llm-trace, struct-ft). The rest are the offline-first FastAPI services.

| # | Project | What it is | Stack | Live | Docs |
|---|---|---|---|---|---|
| 1 | **persona-twin** | RAG digital-twins: chunking/embedding/rerank, eval, streaming chat, observability | FastAPI · Mongo Atlas · Vite | [open ↗](https://persona-twin.demo.tanglement.ai) | [README](projects/persona-twin/README.md) |
| 2 | **tanglement-showcase** | P2P multi-provider LLM routing network (proprietary showcase) | spec · Next.js | [open ↗](https://tanglement-teaser-mtvc.onrender.com) | [README](projects/tanglement-showcase/README.md) |
| 3 | **pii-redactor** | PII detect/redact — regex+checksum core + LLM NER | FastAPI · UI | [open ↗](https://pii-redactor.demo.tanglement.ai) | [README](projects/pii-redactor/README.md) |
| 4 | **evalkit** | Offline-first LLM eval toolkit + LLM-judge + regression gate | FastAPI · UI | [open ↗](https://evalkit.demo.tanglement.ai) | [README](projects/evalkit/README.md) |
| 5 | **doc-extract** | Schema-driven extraction + provenance + LLM fill | FastAPI · UI | [open ↗](https://doc-extract.demo.tanglement.ai) | [README](projects/doc-extract/README.md) |
| 6 | **agent-sandbox** | ReAct agent over safe tools — rule or LLM planner | FastAPI · UI | [open ↗](https://agent-sandbox.demo.tanglement.ai) | [README](projects/agent-sandbox/README.md) |
| 7 | **promptguard** | LLM-firewall: injection/secret/PII + LLM classifier | FastAPI · UI | [open ↗](https://promptguard.demo.tanglement.ai) | [README](projects/promptguard/README.md) |
| 8 | **synth-data** | Deterministic PII-free synthetic data + LLM fields | FastAPI · UI | [open ↗](https://synth-data.demo.tanglement.ai) | [README](projects/synth-data/README.md) |
| 9 | **forecast** | Classic-ML forecasting + anomalies (no-LLM core) | FastAPI · UI | [open ↗](https://forecast.demo.tanglement.ai) | [README](projects/forecast/README.md) |
| 10 | **multimodal-ocr** | OCR → PII → box-level redaction + LLM NER | FastAPI · UI | [open ↗](https://multimodal-ocr.demo.tanglement.ai) | [README](projects/multimodal-ocr/README.md) |
| 11 | **reconcile** | Document line-item reconciliation — extract → diff vs baseline + market → recoverable $ → review queue | FastAPI · UI | [open ↗](https://reconcile.demo.tanglement.ai) | [README](projects/reconcile/README.md) |
| 12 | **llm-gateway** | Provider-agnostic LLM gateway — firewall + PII/secret redaction + routing + tamper-evident audit | FastAPI · UI | [open ↗](https://llm-gateway.demo.tanglement.ai) | [README](projects/llm-gateway/README.md) |
| 13 | **slo-kit** | Instrumented SRE reference — RED metrics, SLOs + error budgets, traces, incident-burn demo | FastAPI · UI | [open ↗](https://slo-kit.demo.tanglement.ai) | [README](projects/slo-kit/README.md) |
| 14 | **field-vault** | Field-level de-identification + least-privilege access + tamper-evident audit for regulated records | FastAPI · UI | [open ↗](https://field-vault.demo.tanglement.ai) | [README](projects/field-vault/README.md) |
| 15 | **rtc-guard** | Scoped WebRTC access tokens + adversarial test suite + AV-pipeline threat model | FastAPI · UI | [open ↗](https://rtc-guard.demo.tanglement.ai) | [README](projects/rtc-guard/README.md) |
| 16 | **rate-atlas** | Normalize inconsistent price-transparency files → one model; compare negotiated rates across payers | FastAPI · SQLite · UI | [open ↗](https://rate-atlas.demo.tanglement.ai) | [README](projects/rate-atlas/README.md) |
| 17 | **attack-surface** | CT-log enumeration → service fingerprint → SOC 2 / ISO 27001 control-mapped exposure report | FastAPI · UI | [open ↗](https://attack-surface.demo.tanglement.ai) | [README](projects/attack-surface/README.md) |
| 18 | **txn-ledger** | High-volume contributions store — partitioned schema, query-plan tuning, FEC rollups, surge load test | FastAPI · SQLite · UI | [open ↗](https://txn-ledger.demo.tanglement.ai) | [README](projects/txn-ledger/README.md) |
| 19 | **agent-factory** | Build a tool-using agent from a declarative spec — template-simple or deep (prompt/tools/planner/model/guardrails); LLM or rule planner | FastAPI · UI | [open ↗](https://agent-factory.demo.tanglement.ai) | [README](projects/agent-factory/README.md) |
| 20 | **trueline** | Invoice line-item verification — LLM extract → verify math in code → reconcile vs PO + catalog → flag recoverable $ → review → eval. Realtime, multi-tenant. *(sign in to try)* | Next.js · Convex · Clerk · LLM | [open ↗](https://trueline.demo.tanglement.ai) | [README](projects/trueline/README.md) |
| 21 | **postureline** | Security posture & compliance — one engine, two scanners: warehouse (Snowflake masking-policy-as-code + k-anonymity + CI gate) and internet-exposure (SOC 2/HIPAA/ISO 27001/NIST/CMMC crosswalk + board report) | FastAPI · DuckDB/Snowflake-SQL · Terraform | [open ↗](https://postureline.demo.tanglement.ai) | [README](projects/postureline/README.md) |
| 22 | **relaytoken** | Scoped WebRTC room access tokens on the livekit/protocol auth lib + 8/8 adversarial breaker suite + LLM grant-risk linter | Go · WebRTC JWT | [open ↗](https://relaytoken.demo.tanglement.ai) | [README](projects/relaytoken/README.md) |
| 23 | **cycleledger** | High-volume contributions data layer — Postgres cycle-partitioning, FEC rollups, EXPLAIN-as-artifact, NL→SQL behind a read-only SQL guard | Ruby on Rails · Postgres · Sidekiq | [open ↗](https://cycleledger-jxmr.onrender.com) | [README](projects/cycleledger/README.md) |
| 24 | **quorum** | Vendor-neutral multi-agent orchestrator — workflow DAG + parallel fan-out, with PII redaction + tamper-evident audit baked into the engine | FastAPI · multi-agent | [open ↗](https://quorum.demo.tanglement.ai) | [README](projects/quorum/README.md) |
| 25 | **burnrate** | Instrumented Flask SRE service — Prometheus RED metrics, multi-window SLO burn rate, TaskTiger tasks, GitOps smoke-gated rollback, LLM incident summary | Flask · Prometheus · ArgoCD | [open ↗](https://burnrate.demo.tanglement.ai) | [README](projects/burnrate/README.md) |
| 26 | **baseplate** | Platform paved-road — reusable Terraform/EKS/RDS + ArgoCD + golden CI, a self-service LLM service-scaffolder, and data-quality-as-an-SLI ingest | FastAPI · Terraform · k8s | [open ↗](https://baseplate.demo.tanglement.ai) | [README](projects/baseplate/README.md) |
| 27 | **arbiter** | OpenAI-compatible LLM gateway + cost/quality router — observe vs route modes; reroutes to cheaper/local models only when **measured** quality (real shadow-judging) clears a floor; + prompt-prefix & response caching; ranked savings analytics | FastAPI · SQLite · OpenAI-compatible | [open ↗](https://arbiter.demo.tanglement.ai) | [README](projects/arbiter/README.md) |
| 28 | **vigil** | Observability/SOC monitor for the whole portfolio — uptime/latency/error-rate, control-mapped (SOC2/HIPAA/NIST) findings, alerting, an LLM incident summary; tiered auth (guest→admin) | FastAPI · SQLite · UI | [open ↗](https://vigil.demo.tanglement.ai) | [README](projects/vigil/README.md) |
| 29 | **counsel** | Grounded, trust-gated personal-finance copilot — code decides every number, the LLM only narrates (citations validated + figures verified against code), and actions need human approval (simulated apply, ledger never mutated); guardrail refuses fair-lending/advice asks | FastAPI · Pydantic · LLM | [open ↗](https://counsel.demo.tanglement.ai) | [README](projects/counsel/README.md) |
| 30 | **rag-lab** | RAG experiment bench — labelled corpus, a grid of chunking/embedding/rerank choices, retrieval-quality leaderboard | FastAPI · Pydantic · LLM | [open ↗](https://rag-lab.demo.tanglement.ai) | [README](projects/rag-lab/README.md) |
| 31 | **mcp-forge** | MCP server plus a tool-using agent over four deterministic JSON-schema tools | FastAPI · Pydantic · LLM | [open ↗](https://mcp-forge.demo.tanglement.ai) | [README](projects/mcp-forge/README.md) |
| 32 | **agent-evals** | Agent trajectory evaluation — 30 tasks, a 12-config leaderboard, per-task diff against the gold path | FastAPI · Pydantic · LLM | [open ↗](https://agent-evals.demo.tanglement.ai) | [README](projects/agent-evals/README.md) |
| 33 | **llm-trace** | LLM observability — OpenTelemetry GenAI spans, waterfall, token and cost per span, prompt v1 vs v2 comparison | FastAPI · Pydantic · LLM | [open ↗](https://llm-trace.demo.tanglement.ai) | [README](projects/llm-trace/README.md) |
| 34 | **struct-ft** | Schema-constrained extraction with a validate-and-repair loop, fine-tune dataset builder and before/after eval | FastAPI · Pydantic · LLM | [open ↗](https://struct-ft.demo.tanglement.ai) | [README](projects/struct-ft/README.md) |
| 35 | **synthetic-market-research-agents** | Market-research agents: panel, interviews, coding, simulation, verified report | FastAPI · SQLite · LLM | [open ↗](https://synthetic-market-research-agents.demo.tanglement.ai) | [README](projects/synthetic-market-research-agents/README.md) |
| 36 | **patient-trajectory-agent-bench** | Agent environment over simulated patient trajectories: outcome verifier, reward-hack detector, benchmark, LLM planner | FastAPI · LLM | [open ↗](https://patient-trajectory-agent-bench.demo.tanglement.ai) | [README](projects/patient-trajectory-agent-bench/README.md) |
| 37 | **plain-english-ui-checker** | Plain-English goals checked by an agent in a headless browser: plan cache, self-healing repairs, pause/take over, eval | TypeScript · Playwright · LLM | [open ↗](https://plain-english-ui-checker.demo.tanglement.ai) | [README](projects/plain-english-ui-checker/README.md) |
| 38 | **model-eval-sandbox** | Isolated, audited evaluation of a customer model: scoped sandbox, inference broker, hash-chained audit, red-team suite, onboarding timer | FastAPI · SQLite · LLM | [open ↗](https://model-eval-sandbox.demo.tanglement.ai) | [README](projects/model-eval-sandbox/README.md) |
| 39 | **diligence-memo-agent** | Cited extraction over a messy deal-document bundle (sideways scan, amendment chain, redacted PII): every term links to a page and span, absent terms answer not found and go to a review queue, corrections are audit-logged, per-document-type eval with a regression gate. | FastAPI · SQLite · UI | [open ↗](https://diligence-memo-agent.demo.tanglement.ai) | [README](projects/diligence-memo-agent/README.md) |
| 40 | **workflow-automation-finder** | Finds what to automate from a process log, builds and validates a webhook + MCP integration, diagnoses a drifted one, measures payoff | FastAPI · MCP · RAG | [open ↗](https://workflow-automation-finder.demo.tanglement.ai) | [README](projects/workflow-automation-finder/README.md) |
| 41 | **marketing-data-agent** | Data agent for a customer warehouse: model-written SQL behind a read-only guard, results re-computed independently, refusals before any model call, approved-and-simulated campaign brief, cost trace, per-class eval | FastAPI · SQLite · LLM | [open ↗](https://marketing-data-agent.demo.tanglement.ai) | [README](projects/marketing-data-agent/README.md) |
| 42 | **agent-harness-bench** | Workplace agent harness — act/ask/quiet policy, approval gates, crash-safe resume, injection and tenant checks, prompt regression gate | FastAPI · SQLite · SSE · LLM | [open ↗](https://agent-harness-bench.demo.tanglement.ai) | [README](projects/agent-harness-bench/README.md) |
| 43 | **fragmented-data-entity-resolver** | Links records across fragmented sources without exposing raw fields (hashes + Bloom filters), rule engine with vetoes, AI-triaged review queue, audit log, per-source precision/recall and a regression gate | FastAPI · UI · LLM | [open ↗](https://fragmented-data-entity-resolver.demo.tanglement.ai) | [README](projects/fragmented-data-entity-resolver/README.md) |
| 44 | **auction-listing-ingest-agent** | Feed onboarding agent: a partner changes its listing format, the pipeline halts, the agent proposes a mapping fix that code verifies against other feeds, a human approves; abstains when nothing can be mapped; per-class eval | TypeScript · Node · LLM | [open ↗](https://auction-listing-ingest-agent.demo.tanglement.ai) | [README](projects/auction-listing-ingest-agent/README.md) |
| 45 | **ci-cd-supply-chain-guard** | Security guard for a CI/CD pipeline and a Mac fleet: read-only agent with scope guard and kill switch, findings with file-and-line evidence, look-alikes cleared, SOC 2 evidence pack, fleet change threat model with approval gate, per-class eval | FastAPI · UI · LLM | [open ↗](https://ci-cd-supply-chain-guard.demo.tanglement.ai) | [README](projects/ci-cd-supply-chain-guard/README.md) |
| 46 | **dependency-risk-scanner-platform-ops** | On-call agent for a package-scan pipeline: tests six causes of an SLO page, sizes a capacity change against a Postgres/node/cost blast-radius check, approval gate, hash-chained audit, per-type eval | FastAPI · UI · LLM | [open ↗](https://dependency-risk-scanner-platform-ops.demo.tanglement.ai) | [README](projects/dependency-risk-scanner-platform-ops/README.md) |
| 47 | **exchange-delivery-and-slo-console** | Delivery and reliability console for a low-latency exchange: staged rollout with SLO gates and automatic rollback (canary and blue/green), incident agent whose conclusions link to evidence, approval-gated actions with hash-chained audit, Terraform plan review, blameless postmortem draft, eval with regression gate | FastAPI · UI · LLM | [open ↗](https://exchange-delivery-and-slo-console.demo.tanglement.ai) |
| 48 | **coding-agent-workspace-harness** | Coding-agent harness: isolated workspaces, schema-checked tool calls, human approval gate, injection guard, crash-safe resume, per-behaviour eval gate | Go · SSE · LLM | [open ↗](https://coding-agent-workspace-harness.demo.tanglement.ai) | [README](projects/coding-agent-workspace-harness/README.md) |
| 49 | **rl-env-platform** | Run registry and job runner for RL environment domains: provenance per run, per-slice comparison, regression gate that names the slice, retries, and an AI summary whose numbers are checked against the registry. | FastAPI · SQLite · LLM | [open ↗](https://rl-env-platform.demo.tanglement.ai) | [README](projects/rl-env-platform/README.md) |
| 50 | **network-change-and-maintenance-planner** | Change planner for a multi-vendor GPU Ethernet fabric: blast radius and tenant quiet windows decide APPROVE / CONDITIONS / REJECT, vendor CLI and Ansible plan with a proven rollback, on-call triage agent over mixed-vendor logs and optics behind an approval gate |
| 51 | **operational-readiness-review-agent** | Readiness review of a platform service: 24 checks, SLOs with error-budget policy and burn-rate rules, postmortems linked to each gap, repeat-failure patterns, incident replay tied to its gap, approval gate, per-type eval | FastAPI · UI · LLM | [open ↗](https://operational-readiness-review-agent.demo.tanglement.ai) | [README](projects/operational-readiness-review-agent/README.md) |

> Verify a deployment's contract any time with the smoke suite:
> `cd projects/<name> && ./run.sh smoke --url <live-url>` (see [CONV-5](docs/spec/spec.md)).

See **[ROADMAP.md](ROADMAP.md)** for what's next per project.

## Projects

### [persona-twin](projects/persona-twin/) — v0.14.1

Query AI **digital twins** of synthetic personas, grounded in retrieved
data with citations.

- **RAG as an architecture** — swappable chunking (fixed / semantic /
  content-aware), embeddings, vector search (MongoDB Atlas
  `$vectorSearch` + in-memory fallback), and reranking stages
- **Persona layer** — personas profiled on the HEXACO personality
  framework; style from the profile, facts from retrieval
- **Multi-provider LLM routing** — OpenAI + Anthropic behind one
  interface: structured outputs, error fallback, cost/latency-aware
  selection from a declarative model registry
- **Layered evaluation** — retrieval hit-rate, grounding/faithfulness,
  and answer quality measured separately, with a write-up on why a single
  "fidelity %" hides what matters
- **Data governance** — deterministic PII redaction at ingest; sample data
  is synthetic and clearly fictional, and it also runs on your own real data

```sh
cd projects/persona-twin
./run.sh setup && ./run.sh demo   # runs fully offline, no .env required
```

![persona-twin UI](projects/persona-twin/docs/screenshot.png)

### [tanglement-showcase](projects/tanglement-showcase/) — work showcase

Curated public showcase of **Tanglement.ai** — a decentralized, peer-to-peer,
multi-provider **LLM routing network** (founding-engineer work by Marc
Bittner). Client-side routing picks the best provider per request and calls it
directly with the user's own keys (no proxy, no stored credentials); nodes
share routing intelligence over a Chord DHT + gossip mesh.

- **`docs/spec/`** — the multi-section technical specification (architecture,
  routing, security, protocols, DHT/NAT-traversal, ops, dev plan)
- **`demo-site/`** — the public **[teaser site](https://tanglement-teaser-mtvc.onrender.com)**
  (Next.js, live on Render)
- **`code/git-encrypt/`** — a self-contained, stdlib-only Go CLI sample
  (transparent git file encryption, ECDH/ECDSA)
- **Pitch deck** — PDF (viewable) + PPTX source

> ⚠️ **Proprietary — all rights reserved.** This directory is published for viewing only
> and carries its own [LICENSE](projects/tanglement-showcase/LICENSE)
> (all rights reserved). The production backend is private.

![Tanglement.ai teaser](projects/tanglement-showcase/docs/screenshot.png)

### [pii-redactor](projects/pii-redactor/) — v0.1.0

Deterministic **PII detection & redaction** — a small FastAPI service plus a
zero-build web UI. Regex detectors confirmed by checksums (Luhn for cards,
mod-97 for IBANs) and range checks (IPv4), so a random run of digits isn't
blindly flagged.

- **Validated detection** — EMAIL / PHONE / SSN / CREDIT_CARD / IP / IBAN /
  STREET_ADDRESS, with non-overlapping priority-resolved spans
- **Five redaction styles** — token, label, mask, partial (keep last 4), and
  deterministic hash; same value → same placeholder (coreference preserved)
- **Live UI** — paste text, see PII highlighted by type with counts, switch
  style, copy the result; no model, no network, no secrets

```sh
cd projects/pii-redactor
./run.sh setup && ./run.sh serve   # API + UI at http://localhost:8001
```

![pii-redactor UI](projects/pii-redactor/docs/screenshot.png)

### [evalkit](projects/evalkit/) — v0.1.0

A deterministic, **offline-first LLM evaluation toolkit** — library + FastAPI
service + web UI. Score predictions against references across layered metrics,
gate releases on per-metric thresholds, and compare runs (model A vs B).

- **Layered metrics** — exact-match, contains, token-F1, deterministic semantic
  similarity (hashed-embedding cosine), refusal agreement; each scores a pair
  in [0,1] so they compose into one report
- **Regression gate + run compare** — pass/fail thresholds for CI, and
  per-metric `{baseline, candidate, delta}` diffs
- **Live UI** — paste `prediction ||| reference` lines, pick metrics, set
  thresholds, see aggregate bars, a gate badge, and a per-item table; no model

```sh
cd projects/evalkit
./run.sh setup && ./run.sh serve   # API + UI at http://localhost:8002
```

![evalkit UI](projects/evalkit/docs/screenshot.png)

### [doc-extract](projects/doc-extract/) — v0.1.0

**Schema-driven structured extraction** — pull typed fields from documents
(invoices, resumes, contact blocks) with per-field confidence, type
validation/normalization, and provenance spans. Deterministic; no model.

- **Two strategies** — label-anchored capture, then global-pattern fallback;
  values are type-validated (date → ISO, money → number, email/phone/url regex)
- **Provenance** — every value carries the `[start,end)` span it came from, so
  matches are highlightable and auditable
- **Live UI** — paste a document, pick a schema, see highlighted matches, a
  confidence-scored fields table, and clean JSON output

```sh
cd projects/doc-extract
./run.sh setup && ./run.sh serve   # API + UI at http://localhost:8003
```

![doc-extract UI](projects/doc-extract/docs/screenshot.png)

### [agent-sandbox](projects/agent-sandbox/) — v0.1.0

A **ReAct-style agent** over safe, deterministic tools — it reasons, calls a
tool, observes, and chains results across steps, emitting a full
thought→action→observation trace. Deterministic; an LLM planner plugs in behind
the same interface.

- **Sandboxed tools** — calculator (whitelisted AST eval, never `eval`), unit
  convert, date-diff, KB search; pure and offline
- **Multi-step chaining** — e.g. "20% of the days between two dates" runs
  `date_diff` then feeds the result into `calculator`
- **Trace UI** — paste a query, watch each step's thought, tool call, and
  observation, then the final answer

```sh
cd projects/agent-sandbox
./run.sh setup && ./run.sh serve   # API + trace UI at http://localhost:8004
```

![agent-sandbox UI](projects/agent-sandbox/docs/screenshot.png)

### [promptguard](projects/promptguard/) — v0.1.0

A deterministic **LLM-firewall** — scan prompts for injection & jailbreaks and
responses for secret & PII leakage. Returns `allow`/`flag`/`block` with a risk
score and findings; never echoes a secret it catches.

- **Direction-aware rules** — injection/jailbreak on input, secret/PII leakage
  on output, with severity-driven verdicts
- **Safe by construction** — secret/PII findings report category + length only,
  so logs and responses can't leak detected values
- **Live UI** — paste text, pick a direction, see the verdict, findings
  highlighted by category, and a detections table

```sh
cd projects/promptguard
./run.sh setup && ./run.sh serve   # API + UI at http://localhost:8005
```

![promptguard UI](projects/promptguard/docs/screenshot.png)

### [synth-data](projects/synth-data/) — v0.1.0

Deterministic, **PII-free synthetic dataset generation** — library + FastAPI +
UI. Define a schema (or pick a preset), set rows + seed, get reproducible JSON
or CSV. The data the rest of the portfolio runs on.

- **Deterministic** — same schema/seed → identical rows (seeded), so fixtures
  are reproducible and diffable
- **PII-free by construction** — RFC 2606 `example.*` emails, reserved
  `555-01xx` phones, fictional name/city/company pools; can't collide with real
  people
- **Live UI** — pick a preset, edit the schema, generate → table preview with
  copy-as-JSON / copy-as-CSV

```sh
cd projects/synth-data
./run.sh setup && ./run.sh serve   # API + UI at http://localhost:8006
```

![synth-data UI](projects/synth-data/docs/screenshot.png)

### [forecast](projects/forecast/) — v0.2.0

Classic-ML **time-series forecasting + anomaly detection** — library + FastAPI +
chart UI. The portfolio's non-LLM project: hand-rolled statistics with proper
backtesting and uncertainty.

- **Methods** — naive, mean, linear trend, SES, Holt, seasonal-naive, or `auto`
  (chosen by holdout-backtest MAE), with a 95% confidence band
- **Backtested** — MAE/RMSE/MAPE on a held-out tail, returned for auditability
- **Anomalies** — rolling z-score (past-only); plus an inline SVG chart of
  history, forecast, band, and anomaly points

```sh
cd projects/forecast
./run.sh setup && ./run.sh serve   # API + chart UI at http://localhost:8007
```

![forecast UI](projects/forecast/docs/screenshot.png)

### [multimodal-ocr](projects/multimodal-ocr/) — v0.1.0

An **OCR → PII-detection → box-level redaction** pipeline — library + FastAPI +
UI that blacks out PII *on the page*, not just in the text.

- **Box-level redaction** — maps each PII span back to the OCR tokens it covers
  and redacts those bounding boxes
- **Pluggable OCR** — deterministic/offline on bundled sample documents; a
  Tesseract backend is opt-in for arbitrary images
- **Governance-consistent** — validated detection (Luhn), and detected PII is
  never echoed; UI shows the document and a box-redacted copy side by side

```sh
cd projects/multimodal-ocr
./run.sh setup && ./run.sh serve   # API + UI at http://localhost:8008
```

![multimodal-ocr UI](projects/multimodal-ocr/docs/screenshot.png)

### [reconcile](projects/reconcile/) — v0.1.0

**Document line-item reconciliation** — extract line items, diff them against a
baseline and market rates, surface recoverable dollars, and queue exceptions for
review.

- **Deterministic core** — extraction → normalize → diff → recoverable-$ math, with
  an LLM extraction path that falls back to the rule parser offline
- **Review queue** — every flagged line carries its evidence and the target value

```sh
cd projects/reconcile
./run.sh setup && ./run.sh serve   # API + UI at http://localhost:8009
```

![reconcile UI](projects/reconcile/docs/screenshot.png)

### [llm-gateway](projects/llm-gateway/) — v0.1.0

A **provider-agnostic LLM gateway** that puts governance *on the request path* —
firewall → PII/secret redaction → vendor-neutral routing → firewall → tamper-evident
audit.

- **Routing** — Anthropic/OpenAI → Ollama → OpenRouter → deterministic offline, a
  provider used only when its key is set
- **Governance by construction** — redaction before the model and before logging; a
  hash-chained audit that `verify()` can prove untampered

```sh
cd projects/llm-gateway
./run.sh setup && ./run.sh serve   # API + UI at http://localhost:8010
```

![llm-gateway UI](projects/llm-gateway/docs/screenshot.png)

### [slo-kit](projects/slo-kit/) — v0.1.0

An **instrumented SRE reference service** — RED metrics, SLIs/SLOs + error budgets,
OTel-shaped traces, and an injectable incident that burns the budget on demand.

- **Burn rate as a ship/freeze signal** — multi-window burn driving release policy
- **Runbook + smoke-gated deploy** — incident response as an executable artifact

```sh
cd projects/slo-kit
./run.sh setup && ./run.sh serve   # API + UI at http://localhost:8011
```

![slo-kit UI](projects/slo-kit/docs/screenshot.png)

### [field-vault](projects/field-vault/) — v0.1.0

**Field-level de-identification + least-privilege access + a tamper-evident audit**
for regulated records — plus LLM PHI detection in free-text notes and a k-anonymity
re-identification view.

- **Read vs re-identify are distinct, purpose-gated actions**; the audit is value-free
- **LLM finds PHI in prose** that column rules miss; deterministic code redacts + logs

```sh
cd projects/field-vault
./run.sh setup && ./run.sh serve   # API + UI at http://localhost:8012
```

![field-vault UI](projects/field-vault/docs/screenshot.png)

### [rtc-guard](projects/rtc-guard/) — v0.1.0

**Scoped WebRTC access tokens** + an adversarial test suite + an AV-pipeline threat
model — a builder+breaker take on real-time-media auth.

- **Least-privilege grants** bound to a room with short TTLs; never branches on `alg`
- **Adversarial suite** proves forged/escalated/replayed tokens are blocked

```sh
cd projects/rtc-guard
./run.sh setup && ./run.sh serve   # API + UI at http://localhost:8013
```

![rtc-guard UI](projects/rtc-guard/docs/screenshot.png)

### [rate-atlas](projects/rate-atlas/) — v0.1.0

Normalize **inconsistent price-transparency files** into one model and compare
negotiated rates across payers and hospitals.

- **Shape detection → per-shape adapters → one canonical record**; LLM-assisted
  mapping for unknown file formats
- **Outlier flags** (z-score) on the canonical surface

```sh
cd projects/rate-atlas
./run.sh setup && ./run.sh serve   # API + UI at http://localhost:8014
```

![rate-atlas UI](projects/rate-atlas/docs/screenshot.png)

### [attack-surface](projects/attack-surface/) — v0.1.0

**CT-log enumeration → service fingerprint → control-mapped exposure report** —
findings bound to SOC 2 / ISO 27001 controls with a severity-weighted posture and an
LLM exec narrative.

- **Findings → controls → pass/fail roll-up** an auditor can trace to evidence
- **Remediation diff** shows posture moving as criticals are fixed

```sh
cd projects/attack-surface
./run.sh setup && ./run.sh serve   # API + UI at http://localhost:8015
```

![attack-surface UI](projects/attack-surface/docs/screenshot.png)

### [txn-ledger](projects/txn-ledger/) — v0.1.0

A **high-volume contributions store** — partitioned schema, query-plan-as-artifact,
FEC rollups at the $200 threshold, a surge load test, and an NL→SQL copilot.

- **EXPLAIN captured before/after the index** and served as a reviewable artifact
- **NL→SQL behind a read-only guard** that rejects non-SELECT/DDL/injection

```sh
cd projects/txn-ledger
./run.sh setup && ./run.sh serve   # API + UI at http://localhost:8016
```

![txn-ledger UI](projects/txn-ledger/docs/screenshot.png)

### [agent-factory](projects/agent-factory/) — v0.1.0

**Build a tool-using agent from a declarative spec** — template-simple or deep
(prompt / tools / planner / model / guardrails), with an LLM or rule planner.

- **Spec-driven** — the same engine runs many agents; swap the spec, not the code
- **Safe tools + guardrails**; deterministic rule planner offline

```sh
cd projects/agent-factory
./run.sh setup && ./run.sh serve   # API + UI at http://localhost:8017
```

![agent-factory UI](projects/agent-factory/docs/screenshot.png)

### [trueline](projects/trueline/) — v0.1.0

**Invoice line-item verification** — LLM extract → verify the math in code →
reconcile vs PO + catalog → flag recoverable $ → human review → eval. Realtime,
multi-tenant.

- **The LLM only reads; verification is deterministic, idempotent, and measured**
- **Full reactive SaaS** — Next.js + Convex + Clerk; extraction can pipe through a
  host's local Ollama from the browser

```sh
# Live (sign in) is linked in the table above; to run locally:
cd projects/trueline    # see README — needs Convex + Clerk env (Next.js app)
```

![trueline UI](projects/trueline/docs/screenshot.png)

---

**Multi-stack builds (#21–26)** — each net-new, covering Go, Ruby on Rails,
Flask, Next.js and Python services to show breadth across stacks.

### [postureline](projects/postureline/) — v0.1.0

**Security posture & compliance** — one engine, two scanners: a **warehouse** scan
(Snowflake masking-policy-as-code + Terraform, LLM PHI classification, k-anonymity,
CI gate) and an **internet-exposure** scan (SOC 2/HIPAA/ISO 27001/NIST/CMMC crosswalk
+ board report) — one shared findings → control-crosswalk → posture → narrative pipeline.

- **Findings → multi-framework control crosswalk → posture → LLM narrative → diff**
- **Generates real Snowflake `MASKING`/`ROW ACCESS POLICY` DDL + Terraform**

```sh
cd projects/postureline
./run.sh setup && ./run.sh serve   # API + UI at http://localhost:8025
```

### [relaytoken](projects/relaytoken/) — Go

**Scoped WebRTC room access tokens in Go**, built on the open-source
`livekit/protocol` auth library — mint/verify real JWT grants, an 8/8 adversarial
breaker suite, and an LLM grant-risk linter.

- **Real go-jose JWTs**, room-scoped, TTL-clamped; never trusts the header `alg`
- **Breaker proves** forged/escalated/replayed/cross-room tokens are rejected

```sh
cd projects/relaytoken
./run.sh build && ./run.sh run   # http://localhost:8080  (./run.sh demo for offline)
```

### [cycleledger](projects/cycleledger/) — Ruby on Rails

A **high-volume contributions data layer** in Rails — PostgreSQL declarative
cycle-partitioning, FEC rollups, EXPLAIN-as-artifact, Sidekiq ingest, and an NL→SQL
copilot behind a read-only SQL guard.

- **Partition pruning + covering index** surfaced via `EXPLAIN (ANALYZE, FORMAT JSON)`
- **NL→SQL guard** rejects non-SELECT / multi-statement / DDL injection (HTTP 422)

```sh
cd projects/cycleledger
./run.sh setup && ./run.sh serve   # needs PostgreSQL; see README for DATABASE_URL
```

### [quorum](projects/quorum/) — v0.1.0

A **vendor-neutral multi-agent orchestrator** — runs a declarative workflow DAG with
parallel fan-out, with PII redaction + a tamper-evident audit baked into the engine
(not per workflow).

- **Replicable pattern** — new use case = new WorkflowSpec, same governed engine
- **Ships contract-review + policy-QA workflows**; routes across any provider or offline

```sh
cd projects/quorum
./run.sh setup && ./run.sh serve   # API + UI at http://localhost:8021
```

### [burnrate](projects/burnrate/) — v0.1.0

An **instrumented Flask SRE service** — real `prometheus_client` RED metrics,
multi-window SLO burn rate, TaskTiger-shaped Redis tasks, GitOps smoke-gated
rollback, and an LLM incident summary.

- **`/metrics`** is genuine Prometheus exposition; burn rate drives page-vs-ticket
- **ArgoCD + k8s + GitHub Actions** merge→prod→rollback artifacts included

```sh
cd projects/burnrate
./run.sh setup && ./run.sh serve   # API + dashboard at http://localhost:8023
```

### [baseplate](projects/baseplate/) — v0.1.0

A **platform paved-road** — reusable Terraform (EKS/RDS/IRSA) + ArgoCD + a golden
CI/CD, a self-service **LLM service-scaffolder**, and a price-transparency ingest with
**data-quality as an SLI**.

- **Scaffolder** turns a free-text service description into paved-road files
  (Dockerfile / k8s / Terraform / ArgoCD / CI / SLO)
- **IaC is illustrative** ("what the platform provides"), clearly marked

```sh
cd projects/baseplate
./run.sh setup && ./run.sh serve   # API + UI at http://localhost:8024
```

### [arbiter](projects/arbiter/) — v0.1.0

An **OpenAI-compatible LLM proxy** that learns from real traffic where you overpay for
model quality you don't need, then reroutes to cheaper/local models — **only when
measured quality clears a floor** you set. It also finds and applies prompt-prefix and
response caching.

- **observe** mode shadow-judges cheaper candidates (real LLM-judge + heuristics) and
  emits ranked savings opportunities; **route** mode reroutes transparently
- **floor = hard gate, $/quality-point = tiebreak**; savings always shown next to a
  *measured* quality-retention number (never a fabricated benchmark)
- Three strategies: route · prompt-cache (Anthropic `cache_control`) · response-cache

```sh
cd projects/arbiter
./run.sh setup && ./run.sh demo    # then ./run.sh serve — proxy + UI at http://localhost:8030
```

## Roadmap

See [ROADMAP.md](ROADMAP.md) for the prioritized cross-cutting plan and each
project's v0.2.0 milestone (per-project detail in `docs/spec/development-plan.md`).

## Repository conventions

- One directory per project under `projects/`, each with its own spec
  (`docs/spec/`), a production-grade `run.sh`, tests, and docs
- No secrets in the repo — environment variables via gitignored `.env`,
  placeholder `.env.example` committed per project
- All sample data is synthetic and fictional; the demos also run on your own real data
- **Shared UX/LLM spine** — every web demo carries a system-aware dark/light theme
  (persisted), an About/stack panel, and one vendored multi-provider LLM router
  (`paid → local Ollama → free → deterministic offline`); the **local tier is
  browser→host** (the page runs your own `localhost` Ollama), so cloud demos use your
  local model without the server reaching it

## License

**Proprietary — all rights reserved.** This repository is public and
source-available for viewing, evaluation, and portfolio purposes only; it is
**not** open source. See [LICENSE](LICENSE). No right to use, copy, modify, or
distribute is granted without explicit prior written permission.
`projects/tanglement-showcase/` carries its own proprietary
[LICENSE](projects/tanglement-showcase/LICENSE).
