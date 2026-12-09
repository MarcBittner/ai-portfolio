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
- **[agent-platform-sdk](https://agent-platform-sdk.demo.tanglement.ai)** — Shared agent runtime with a support agent and a clinical decision-support agent: one action gate (roles, replay protection, validation, tamper-evident audit), model output checked by code, eval gate and incident-to-eval loop.
- **[evalkit](https://evalkit.demo.tanglement.ai)** — LLM evaluation toolkit with an LLM judge and a CI regression gate.
- **[agent-platform-front-door](https://agent-platform-front-door.demo.tanglement.ai)** — One front door for company agents: identity, MCP tool grants, model routing by data class, budgets, a gate for routing changes and cost per finished task.
- **[ai-document-review-rubric](https://ai-document-review-rubric.demo.tanglement.ai)** — Rubric reviewer for AI-written design docs, API specs, migration plans and runbooks, calibrated against human labels, with a regression gate.
- **[agent-factory](https://agent-factory.demo.tanglement.ai)** — Declarative tool-using agent builder with guardrails and a swappable planner.
- **[quorum](https://quorum.demo.tanglement.ai)** — Multi-agent workflow DAG with parallel fan-out, PII redaction and tamper-evident audit.
- **[llm-gateway](https://llm-gateway.demo.tanglement.ai)** — LLM gateway with firewall, PII/secret redaction, routing and a tamper-evident audit log.
- **[slo-kit](https://slo-kit.demo.tanglement.ai)** — SRE for AI services: RED metrics, SLOs, error budgets and traces.
- **[payer-call-agent-desk](https://payer-call-agent-desk.demo.tanglement.ai)** — An AI agent that phones health plans for a clinic: works the phone menu from the prompts it hears, gives only the identifiers asked and declines an SSN, redacts patient data before any model call, files the call outcome (claim status, eligibility, prior authorization) with every model value checked against the call, and holds uncertain calls for a person; 12-call eval over 3 plans with an auto-file accuracy gate.
- **[reasoning-step-tutor](https://reasoning-step-tutor.demo.tanglement.ai)** — Step-by-step maths tutor: code verifies each line and names the first misconception, the model asks one guiding question that code checks for answer leaks, mastery comes from a replayable event log, teacher/student roles.
- **[embeddable-deal-agent-widget](https://embeddable-deal-agent-widget.demo.tanglement.ai)** — A revenue agent added to a page with one script tag: strict CSP, WebSocket streaming, model-proposed tool calls that code checks, tenant isolation in Postgres, human approval before any email, MCP endpoint.

## More demos

- [auth-platform-failure-mode-explorer](https://auth-platform-failure-mode-explorer.demo.tanglement.ai) — Failure-mode explorer for an auth and identity platform: injected IdP outage, key rotation, rate-limit storm and failovers with simulated blast radius and error-budget burn, a diagnosis agent with linked evidence, approval-gated mitigations and an agent access policy check.
- [ai-soc-platform-ops](https://ai-soc-platform-ops.demo.tanglement.ai) — Operations agent for an AI security-analyst platform on GKE and AKS: metrics, deploys and Terraform or Pulumi applies, cost and latency per investigation, gated fixes with an audit trail, and an offline eval over seeded incidents.
- [pulumi-preview-risk-reviewer](https://pulumi-preview-risk-reviewer.demo.tanglement.ai) — Reviews a Pulumi preview for an AI-workload platform on GKE and AKS: stateful replaces, open ingress, plaintext secrets, capacity against the next growth step, missing observability and cloud parity, with a gated apply and an offline eval.
- [pentest-agent-orchestrator](https://pentest-agent-orchestrator.demo.tanglement.ai) — Autonomous security agent: planner, workers and a verifier on a bundled vulnerable shop, with a scope guard, a kill switch and an eval against seeded ground truth.
- [datacenter-physical-cyber-security-ops](https://datacenter-physical-cyber-security-ops.demo.tanglement.ai) — A security agent reviews one simulated single-tenant data-center site: firewall, remote-management controllers, tunnels, logs, vulnerabilities, intrusion alerts, doors, badges and cameras joined into one timeline, verified, scored against seeded ground truth, with a scope guard, a kill switch and a commissioning checklist.
- [flow-abuse-detection-platform](https://flow-abuse-detection-platform.demo.tanglement.ai) — Network abuse detection from sampled flow records: scans, botnet C2, spam, proxy farms and DDoS found per class, a policy ladder with approval-gated Flowspec, scrubbing and null-route responses, appeals, and an eval of false positives against false negatives and of what sampling costs.
- [gpu-fabric-network-monitor](https://gpu-fabric-network-monitor.demo.tanglement.ai) — Network monitor for a GPU training fabric: link telemetry turned into lost GPU-hours and an error-budget burn, NetBox-style reconciliation of cabling and firmware, change verification, a cited root cause and approval-gated fixes, with a seeded eval.
- [gateway-appsec-review-agent](https://gateway-appsec-review-agent.demo.tanglement.ai) — AppSec review agent for a Python LLM gateway: static rules, generated authorization tests, a fuzzer and prompt-injection probes, a verifier with negative controls, a CVSS-ranked report with proof-of-concept requests, a scope guard, a kill switch and an eval against seeded ground truth.
- [product-security-review-workbench](https://product-security-review-workbench.demo.tanglement.ai) — Reads design documents for threats and open gaps (quoting the sentence behind each), assigns a review tier, and triages bug-bounty reports with computed severity, duplicate handling and systemic-class grouping; a checked model summary and an eval gate.
- [tenant-isolation-pr-reviewer](https://tenant-isolation-pr-reviewer.demo.tanglement.ai) — Reviews a multi-tenant GraphQL and agent pull request: finds cross-tenant access, missing authorization, injection and unsafe agent tools, replays the exploit before and after a generated patch with a regression test, gates an agent's tool calls against prompt injection, and measures itself against a keyword scanner.
- [access-governance-agent](https://access-governance-agent.demo.tanglement.ai) — access review agent for people, service accounts and AI agents: dormant, excessive, orphaned and shared access, a verifier that rejects look-alikes, approval-gated revocation with an impact simulation, a hash-chained evidence export, a scope guard, a kill switch and an eval against seeded ground truth.
- [jsm-service-desk-agent](https://jsm-service-desk-agent.demo.tanglement.ai) — AI-assisted service desk in the shape of Jira Service Management: request-type triage with a model second opinion, impact-by-urgency priority and SLA clocks, knowledge deflection that cites its article, asset data-quality audit, problem detection, a change approval gate, an injection guard and a generated automation rule and REST payload for every ticket.
- [pharma-feed-incident-desk](https://pharma-feed-incident-desk.demo.tanglement.ai) — support desk for specialty pharmacy, hub and payer data files: schema drift, volume, code and PHI checks, severity, owner and SLA decided by code, a model-drafted customer update whose numbers are checked, and 30-day SLA and recurring-cause metrics.
- [workforce-access-lifecycle-desk](https://workforce-access-lifecycle-desk.demo.tanglement.ai) — IT desk for a remote company: ticket to ordered joiner/mover/leaver plan across SSO, Google Workspace, Slack, Zoom, Atlassian, cloud and device management, shipping lead times, an approval gate that refuses self-approval, a SOC 2 / ISO 27001 access audit, and incident root cause by time and cohort (it abstains when no change fits) with a post-incident review; model text is rejected when it contradicts the evidence.
- [msp-service-offer-builder](https://msp-service-offer-builder.demo.tanglement.ai) — Turns a backup and restore runbook into a tiered, priced managed-service offer: extracts what the runbook commits to, classifies the tier it supports with a gap list, sizes and prices the footprint, maps compliance fit, and checks model-written partner copy with a review gate that rejects absolute promises and numbers the calculator did not produce; roadmap-to-partner recommendations and a workshop-to-launch adoption tracker.
- [agent-access-broker](https://agent-access-broker.demo.tanglement.ai) — just-in-time access for AI agents: SPIFFE identities, a policy file that decides, short-lived sender-constrained tokens, human approval for production writes, alerts and automatic revocation on token replay, a hash-chained audit log and a 114-check eval with prompt-injection twins.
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
- [cloud-cost-guardrail](https://cloud-cost-guardrail.demo.tanglement.ai) — Per-team cloud budgets in Go: forecasts, waste findings, request gating, checked model drafts, split-and-approve change control, eval.
- [governed-agent-launch-desk](https://governed-agent-launch-desk.demo.tanglement.ai) — Launch kit for a governed AI agent: working-backwards plan from customer notes, swappable classifier, human approval queue, pre-launch eval gate, hash-chained audit and monthly review on invoice-exception emails.
- [member-api-query-tuner](https://member-api-query-tuner.demo.tanglement.ai) — Slow-endpoint tuning for a coaching API: a model proposes an index or rewrite, code proves it by running it, the Postgres migration waits for approval, eval.
- [data-api-regression-gate](https://data-api-regression-gate.demo.tanglement.ai) — Release gate for a Postgres-generated REST API: replays requests on real Postgres and PostgREST, blocks latency, row-access and breaking changes, and proves a model's proposed fix by running it.
- [policy-corpus-ingest-api](https://policy-corpus-ingest-api.demo.tanglement.ai) — Policy-notice data platform: three feed layouts parsed and de-duplicated, Chinese notices enriched by a model whose output code checks, bilingual search, cited answers, Terraform reference (Django).
- [loyalty-ledger-engine-advisor](https://loyalty-ledger-engine-advisor.demo.tanglement.ai) — Append-only points ledger in Go: replay finds 5 seeded faults, blast-radius gate, storage-layout model, checked model explanations, eval.
- [cycleledger](https://cycleledger-jxmr.onrender.com) — Rails and Postgres contributions layer with NL-to-SQL behind a read-only guard.
- [txn-ledger](https://txn-ledger.demo.tanglement.ai) — High-volume ledger: partitioning, query-plan tuning, load test.
- [forecast](https://forecast.demo.tanglement.ai) — Classic-ML forecasting and anomaly detection, no LLM.
- [synth-data](https://synth-data.demo.tanglement.ai) — Deterministic PII-free synthetic data generation.
- [multimodal-ocr](https://multimodal-ocr.demo.tanglement.ai) — OCR to PII detection to box-level redaction.
- [rag-lab](https://rag-lab.demo.tanglement.ai) — RAG experiment bench: labelled corpus, a grid of pipeline choices, and a retrieval-quality leaderboard.
- [mcp-forge](https://mcp-forge.demo.tanglement.ai) — MCP server plus a tool-using agent over four deterministic JSON-schema tools.
- [aws-posture-fix-pr-bot](https://aws-posture-fix-pr-bot.demo.tanglement.ai) — Terraform security-posture scanner that drafts gated fix PRs for IAM and S3 findings, with least-privilege policies from a usage log, exception requests, validated model notes and a per-rule eval.
- [social-signal-mcp](https://social-signal-mcp.demo.tanglement.ai) — Social-post ingestion API with an agent-facing MCP endpoint, spike detection and validated model briefings.
- [agent-evals](https://agent-evals.demo.tanglement.ai) — Agent trajectory evaluation: 30 tasks, a 12-config leaderboard, and a per-task diff against the gold path.
- [agent-integration-sandbox](https://agent-integration-sandbox.demo.tanglement.ai) — An agent that calls a mock multi-tenant REST and SOAP dealer backend through typed tools, with approval-gated writes, rollback, per-call traces and cost, and an eval gate.
- [llm-trace](https://llm-trace.demo.tanglement.ai) — LLM observability: OpenTelemetry GenAI spans, a waterfall, token and cost per span, and v1 vs v2 prompt comparison.
- [llm-trace-eval-poc-kit](https://llm-trace-eval-poc-kit.demo.tanglement.ai) — Pre-sales POC kit for agent traces: calibrated hallucination judge, tool-use and latency evals, failure clusters, a regression gate that names the slice, and a success-criteria sheet.
- [struct-ft](https://struct-ft.demo.tanglement.ai) — Schema-constrained extraction with a validate-and-repair loop, plus a fine-tune dataset builder and before/after eval harness.
- [synthetic-market-research-agents](https://synthetic-market-research-agents.demo.tanglement.ai) — Agents run a small market-research study end to end: panel, interviews, coded answers, market simulation and a report whose figures and citations are verified.
- [case-evidence-search-assistant](https://case-evidence-search-assistant.demo.tanglement.ai) — Cited evidence search over a synthetic case file: every answer quotes its source, missing answers go to a review queue, PII is redacted first, actions land in a hash-chained audit log.
- [clinical-intake-agent-review-desk](https://clinical-intake-agent-review-desk.demo.tanglement.ai) — Patient intake agent with tools, code-enforced safety floors and a clinician review queue; agent versions scored against clinician labels behind a safety gate.
- [search-noise-cutter](https://search-noise-cutter.demo.tanglement.ai) — Search agent that cuts the noise: plans queries, drops ad pages, folds copies and flags stale pages with a reason each, and answers with quotes code has checked; plain-search vs agent eval.
- [claim-origination-matching-desk](https://claim-origination-matching-desk.demo.tanglement.ai) — Incident notices become scored, cited case files for human review; people are matched to open claims only through data sources they permit, with an access log, an eval gate against a baseline and a cost panel.
- [patient-trajectory-agent-bench](https://patient-trajectory-agent-bench.demo.tanglement.ai) — Outcome-graded agent environment over simulated patient trajectories: a verifier, a reward-hack detector, a reproducible benchmark and an LLM planner.
- [fde-deployment-tracker](https://deployment-tracker.demo.tanglement.ai) — Customer call notes to a sourced deployment plan, an intake configuration validated against recorded samples, drift flags, delivery-failure diagnosis and playbooks mined across customers.
- [guided-api-integration-sandbox](https://guided-api-integration-sandbox.demo.tanglement.ai) — Onboard a customer onto a background-screening API: workflow map, HCM record mapping, signed webhooks with retries and a breakable receiver, fault diagnosis with escalation, and a read-only SQL console.
- [ivr-crm-payment-flow-simulator](https://ivr-crm-payment-flow-simulator.demo.tanglement.ai) — Turns customer requirements into an IVR call flow, reviews it, then runs a scripted caller through CRM lookup, balance and card payment on mock OAuth APIs with injected faults: a naive and a hardened client side by side, diagnosis from the API log and the processor's charge export.
- [search-api-eval-for-agents](https://search-eval.demo.tanglement.ai) — Search-backend bake-off for agents: a prospect's own questions scored across four retrieval backends on quality, freshness, latency and cost, a trial configuration validated before it is called ready, diagnosis of a broken one, and a cited reference agent.
- [clinical-ai-eval-harness](https://clinical-ai-eval-harness.demo.tanglement.ai) — Independent scoring of triage candidates on synthetic multimodal patient records: doctor-panel credit, de-cuing of leaked answers, an audited grader with a measured error rate, failure clusters and a regression gate that names the slice.
- [agent-harness-bench](https://agent-harness-bench.demo.tanglement.ai) — A workplace agent harness: act, ask or stay quiet, approval gates, injection and tenant checks, crash-safe resume, and a regression gate that blocks a bad prompt.
- [agent-fleet-enterprise-controls](https://agent-fleet-enterprise-controls.demo.tanglement.ai) — Enterprise controls for coding-agent fleets: SSO role mapping, per-action policy, secret redaction, hash-chained audit, kill switch and a model-drafted policy checked by a simulator gate.
- [ai-data-exfiltration-lineage-demo](https://ai-data-exfiltration-lineage-demo.demo.tanglement.ai) — Data lineage for AI usage: follows sensitive data from its source to an AI paste or an agent tool call, decides allow, warn or block (with monitor mode and a pilot scope guard), compares against a content-only control, and scores both on seeded cases.
- [llm-gateway-detection-pipeline](https://llm-gateway-detection-pipeline.demo.tanglement.ai) — Detection and response for an LLM gateway: versioned detections over synthetic gateway, identity, GitHub and CI logs, a runbook per alert, a computed log-coverage report, guarded response, measured precision, recall and time to detect.
- [jenkins-pipeline-migration-assistant](https://jenkins-pipeline-migration-assistant.demo.tanglement.ai) — Converts a Jenkinsfile to pipeline YAML, then reads the YAML back and lists every behaviour as kept, changed, left for a person or lost; flags security gaps and plans migration waves for a fleet of jobs. Code converts and checks, the model ranks what to fix first.
- [sre-pairing-copilot](https://sre-pairing-copilot.demo.tanglement.ai) — A reliability desk for a multi-tenant platform: an incident becomes a timeline, burn rate, release decision and postmortem draft; JVM GC logs and thread dumps are triaged; Terraform diffs are reviewed for IAM, alarms and cost. Code computes, the model words, and its output is checked.
- [threat-hunt-hypothesis-agent](https://threat-hunt-hypothesis-agent.demo.tanglement.ai) — Threat-hunting workbench: a hypothesis becomes bounded queries over synthetic endpoint, identity and network logs; benign look-alikes are dismissed with a reason; a confirmed hunt becomes a detection with a measured false-positive rate. Scope guard, kill switch, seeded eval.
- [ai-deployment-platform-slo-desk](https://ai-deployment-platform-slo-desk.demo.tanglement.ai) — SRE desk for a GPU AI platform: SLO tiers and burn-rate rules, a triage agent that cites its evidence and correlates deploys with GPU and node signals, approval-gated fixes, a drafted blameless postmortem, on-call load report and a seeded eval.
- [api-change-rollout-desk](https://api-change-rollout-desk.demo.tanglement.ai) — A shared-API change desk: breaking changes and gateway standards decided by code, affected teams and their traffic, a model-drafted notice that is fact-checked, an approval gate, a regional canary and agent tool definitions. TypeScript.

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
- [security-program-assessment-assistant](https://security-program-assessment-assistant.demo.tanglement.ai) — Customer intake and Terraform/Kubernetes config to a scored security posture (claimed versus evidenced) across SOC 2, ISO 27001, HIPAA, NIST CSF and CMMC, a prioritised program scheduled by owner capacity, and progress credited only with an evidence link; a config scan finds where the customer's answers are wrong and a model explains findings, checked against the computed facts.
- [secrets-sprawl-migration-assistant](https://secrets-sprawl-migration-assistant.demo.tanglement.ai) — Secrets migration assistant: scan a repo and environment, rank secrets by risk with sources, write the import plan and rotation order, validate it before marking it ready, track the rollout by team, and turn call notes into product and docs feedback.
- [voice-agent-support-automation](https://voice-agent-support-automation.demo.tanglement.ai) — Support-ticket automation for a voice API: finds the cause of each ticket, replays it on a recorded audio sample, verifies the fix, drafts the reply, routes to a person where judgment is needed, and counts the recurring work removed.
- [saas-endpoint-lifecycle-automation](https://saas-endpoint-lifecycle-automation.demo.tanglement.ai) — IT lifecycle automation: an HR request in plain words becomes a joiner, mover or leaver plan across identity, collaboration SaaS and Mac and Windows device managers; privileged access is held for a reviewer, the apply stops at a failure and retries without repeating work, and every action lands in a hash-chained audit log.
- [legacy-estate-aws-cutover-planner](https://legacy-estate-aws-cutover-planner.demo.tanglement.ai) — plans a move of a hand-built server estate to AWS: a model reads ambiguous host notes and a keyword check can overrule it, cutover waves follow dependencies, and it writes Terraform, CloudFormation, a Jenkinsfile and Consul health checks, with a lint for any Terraform you paste.
- [idp-tenant-governance-desk](https://idp-tenant-governance-desk.demo.tanglement.ai) — A workforce identity owner's desk: finds where a tenant's live configuration drifted from its baseline, reconciles HR joiners, movers and leavers into SCIM operations, gates a policy change by who it would lock out, and debugs SAML and OIDC tokens; model-written tickets are checked by code.
- [content-enrichment-pipeline](https://content-enrichment-pipeline.demo.tanglement.ai) — a headless content lake where a save fires a webhook: an AI pipeline fills tags, a summary and an SEO title (each labelled rule, model or extract), one document previews as web, email and social, and a publish gate blocks unprovable claims and unconfirmed model tags.
- [notebook-kernel-pool-tuner](https://notebook-kernel-pool-tuner.demo.tanglement.ai) — Per-user ephemeral notebook kernels with real memory, timeout and network limits and an idle reaper, plus a replay of a day of demand that tests pool settings proposed by a model: code replays each proposal and accepts or rejects it against fixed targets.
- [game-fleet-spike-rollout-desk](https://game-fleet-spike-rollout-desk.demo.tanglement.ai) — Game servers where every live game is pinned to one pod: a simulator replays a viral spike plus a rolling update, a model proposes the autoscaling and drain policy and code grades it by games killed and cost, and three seeded incidents are triaged with citations checked against the evidence.
- [prediction-market-feed-lab](https://prediction-market-feed-lab.demo.tanglement.ai) — Normalizes three prediction-market venue feeds (cents, decimal strings, American odds) into one book, monitors for faults, backtests a cross-venue trade guarded vs unguarded, and has a model triage alerts under a code-owned policy floor and human approval (Java 21).
- [api-to-mcp-workflow-builder](https://api-to-mcp-workflow-builder.demo.tanglement.ai) — A customer's REST API spec becomes MCP tools; one plain-English prompt becomes a validated workflow, run against a signed webhook, tested with a second account, and packaged as a reusable kit.
- [api-contract-gate](https://api-contract-gate.demo.tanglement.ai) — An API change gate: diffs two OpenAPI specs, compiles each team's TypeScript against the regenerated client, and checks the model's non-breaking repair plan before accepting it.
- [causal-model-release-pipeline](https://causal-model-release-pipeline.demo.tanglement.ai) — Release path for a causal graph, a state space forecast and a latent predictor: data contract, gate against the serving champion, drift check, retrain and rollback, with a model reviewer that code overrules when they disagree.
- [ssai-manifest-lab](https://ssai-manifest-lab.demo.tanglement.ai) — A Go service that builds per-session live HLS playlists with server-side ad insertion, lints them for the defects that break playback, runs a concurrent peak-load test, prices an encode ladder against CDN cost, and triages playback incidents; model-written notes may only cite what the code found.
- [spec-sheet-extraction-eval-lab](https://spec-sheet-extraction-eval-lab.demo.tanglement.ai) — Spec sheets and safety data sheets to structured fields: rules read what they can, the model only sees leftovers and its quotes are checked, a golden-set eval gates every change per field. TypeScript.
- [sharded-postgres-query-router](https://sharded-postgres-query-router.demo.tanglement.ai) — Sharding router for Postgres-shaped SQL: plans one-shard, scatter-gather and refused statements, checks every result against an unsharded copy, accepts a model's rewrite only if it returns the same rows, rehearses a 2-to-4 reshard that blocks cutover on a lost write, eval.
- [postgres-columnar-sync-auditor](https://postgres-columnar-sync-auditor.demo.tanglement.ai) — Postgres changes streamed into Parquet and queried with DuckDB: reconciliation catches four sync defects, a model explains the break and code checks it.
- [product-feed-channel-pipeline](https://product-feed-channel-pipeline.demo.tanglement.ai) — a shopping-feed ETL: a messy product CSV is checked against three channel rule sets, code fixes what it can prove, a model proposes the rest and a trust gate validates every proposal, held items say why.
- [merchant-risk-signal-pipeline](https://merchant-risk-signal-pipeline.demo.tanglement.ai) — risk signals on a merchant from five simulated vendors under retry, timeout and circuit-breaker policy, a model that reads the merchant's page behind an evidence gate, and a deterministic verdict with a trace.
- [grounded-application-writer](https://grounded-application-writer.demo.tanglement.ai) — Tailored application drafts where every sentence cites one background fact: requirements mapped to proof or left as gaps, a claim checker that rejects invented numbers and claims, a per-visitor credit meter and a gated eval (FastAPI).
- [llm-red-team-arena](https://llm-red-team-arena.demo.tanglement.ai) — Red-team console for a tool-using AI support agent (SvelteKit, FastAPI, MongoDB): switch four defence layers on one at a time, watch a deterministic judge score attacks, run an adaptive attacker, and read a per-class eval with two named open findings.
- [aba-session-note-claim-desk](https://aba-session-note-claim-desk.demo.tanglement.ai) — Therapy session note to claim: a model codes messy timed note lines, code counts 15-minute units and checks who may bill what and the authorization left, staff confirm, idempotent submit; labelled eval gate.
- [health-center-equity-analytics](https://health-center-equity-analytics.demo.tanglement.ai) — Answers plain-English quality-measure questions for a community health center (diabetes A1c control, blood pressure, cancer screening) by race, language and insurance: a model only turns the question into a validated query, code computes rates with confidence intervals, suppresses small groups and flags equity gaps, refuses patient-level requests, rejects invented numbers in the summary, eval.
- [single-tenant-change-control](https://single-tenant-change-control.demo.tanglement.ai) — Plain-English tenant changes for a single-tenant SaaS fleet: a model reads the request, code enforces residency and isolation rules, a person approves, and a failed health gate rolls back.
- [soc2-evidence-collector](https://soc2-evidence-collector.demo.tanglement.ai) — Provider settings become a SOC 2 pass/fail control matrix with a hashed evidence pack, and legal data requests are held until verified: code decides, a model reads and drafts, and code checks what it says.
- [durable-agent-run-sandbox](https://durable-agent-run-sandbox.demo.tanglement.ai) — Pydantic AI agents with every model and tool call checkpointed, so a run survives a SIGKILL of its worker without repeating its side effect; untrusted code behind seccomp, Landlock and resource limits; per-run scoped credentials, fair-share scheduling, traces and an eval gate.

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
| 52 | **agent-deploy-delivery-console** | The console a forward-deployed engineer would use when AI agents do the building. Three customers are in flight. | FastAPI · UI · LLM | [open ↗](https://agent-deploy-delivery-console.demo.tanglement.ai) | [README](projects/agent-deploy-delivery-console/README.md) |
| 53 | **agent-deployment-architecture-review** | A production-readiness review for an agent deployment. Give it a customer's Helm values, cluster facts, call notes and a batch of agent traces. | FastAPI · UI · LLM | [open ↗](https://agent-arch-review.demo.tanglement.ai) | [README](projects/agent-deployment-architecture-review/README.md) |
| 54 | **agent-deployment-pipeline** | The gates between an AI prototype and production, shown on one working example. | FastAPI · UI · LLM | [open ↗](https://agent-pipeline.demo.tanglement.ai) | [README](projects/agent-deployment-pipeline/README.md) |
| 55 | **agentic-dev-adoption-planner** | A workbench for the engineer who takes a customer from signed contract to governed, working agentic development. | FastAPI · UI · LLM | [open ↗](https://agentic-dev-adoption-planner.demo.tanglement.ai) | [README](projects/agentic-dev-adoption-planner/README.md) |
| 56 | **agent-payment-policy-gate** | A gate that sits between an AI agent and the money it can move. | FastAPI · UI · LLM | [open ↗](https://payment-policy-gate.demo.tanglement.ai) | [README](projects/agent-payment-policy-gate/README.md) |
| 57 | **agent-sandbox-lifecycle** | A coding agent changes a repository inside its own isolated environment. | FastAPI · UI · LLM | [open ↗](https://agent-sandbox-lifecycle.demo.tanglement.ai) | [README](projects/agent-sandbox-lifecycle/README.md) |
| 58 | **agent-trace-eval-demo** | A working demo of the loop an AI team runs on a production agent: look at its traces, find the failures that repeat, turn each pattern into a permanent test, fix the agent, and block any later change that makes one part of it worse. | FastAPI · UI · LLM | [open ↗](https://agent-trace-eval-demo.demo.tanglement.ai) | [README](projects/agent-trace-eval-demo/README.md) |
| 59 | **ai-coaching-telemetry-platform** | A small working version of a hard product problem: people get private AI coaching, their leaders get a measure of whether the organisation is getting better at using AI, and the two never mix. | FastAPI · UI · LLM | [open ↗](https://ai-coaching-telemetry-platform.demo.tanglement.ai) | [README](projects/ai-coaching-telemetry-platform/README.md) |
| 60 | **ai-engineering-task-factory** | An AI factory for engineering work. A queue of eight tickets is handed to coding agents, each working in its own isolated copy of a small fixture repository. | FastAPI · UI · LLM | [open ↗](https://ai-engineering-task-factory.demo.tanglement.ai) | [README](projects/ai-engineering-task-factory/README.md) |
| 61 | **ai-media-generation-pipeline** | The backend of an AI filmmaking tool, small enough to read in an afternoon. | FastAPI · UI · LLM | [open ↗](https://ai-media-generation-pipeline.demo.tanglement.ai) | [README](projects/ai-media-generation-pipeline/README.md) |
| 62 | **ai-release-engineer-agent** | A release-engineering agent for reproducible builds. | FastAPI · UI · LLM | [open ↗](https://ai-release-engineer-agent.demo.tanglement.ai) | [README](projects/ai-release-engineer-agent/README.md) |
| 63 | **ai-transformation-scoping-agent** | The first week of an AI engagement, as a working tool. | FastAPI · UI · LLM | [open ↗](https://scoping-agent.demo.tanglement.ai) | [README](projects/ai-transformation-scoping-agent/README.md) |
| 64 | **asset-custody-ledger** | A small vault platform for high-value physical assets: gold bars, watches and graded cards. Partners send assets in, operations check and store them, customers see and move only their own. | FastAPI · UI · LLM | [open ↗](https://asset-custody-ledger.demo.tanglement.ai) | [README](projects/asset-custody-ledger/README.md) |
| 65 | **attribution-pipeline-ops** | A marketing-data pipeline raises an alert. This agent finds the cause, shows every query it ran, and drafts the fix as a pull request for a person to approve. | FastAPI · UI · LLM | [open ↗](https://attribution-pipeline-ops.demo.tanglement.ai) | [README](projects/attribution-pipeline-ops/README.md) |
| 66 | **aws-connection-triage** | "The connection fails" is the most common thing an infrastructure engineer is asked to explain. | FastAPI · UI · LLM | [open ↗](https://aws-connection-triage.demo.tanglement.ai) | [README](projects/aws-connection-triage/README.md) |
| 67 | **build-fleet-ops-assistant** | An operations assistant for a Nix build farm. | FastAPI · UI · LLM | [open ↗](https://build-fleet-ops-assistant.demo.tanglement.ai) | [README](projects/build-fleet-ops-assistant/README.md) |
| 68 | **ci-cluster-first-responder** | A first-responder agent for the infrastructure behind engineering: CI runners, Kubernetes clusters (cloud and an on-prem accelerator lab) and demo environments. A page fires. | FastAPI · UI · LLM | [open ↗](https://ci-cluster-first-responder.demo.tanglement.ai) | [README](projects/ci-cluster-first-responder/README.md) |
| 69 | **clinical-note-coding-evals** | Turns dental visit notes into procedure codes, each tied to the sentence that supports it, and decides whether a new prompt version is allowed into production. | FastAPI · UI · LLM | [open ↗](https://clinical-note-coding-evals.demo.tanglement.ai) | [README](projects/clinical-note-coding-evals/README.md) |
| 70 | **cloud-agent-orchestrator** | Runs a fleet of coding agents at once. | FastAPI · UI · LLM | [open ↗](https://cloud-agent-orchestrator.demo.tanglement.ai) | [README](projects/cloud-agent-orchestrator/README.md) |
| 71 | **code-evaluation-dataset-builder** | A tool for building datasets that evaluate code-writing models. | FastAPI · UI · LLM | [open ↗](https://code-evaluation-dataset-builder.demo.tanglement.ai) | [README](projects/code-evaluation-dataset-builder/README.md) |
| 72 | **credential-issuance-review** | A reviewer for digital credential projects. A government agency wants to hand out a digital driving licence, a professional licence or a benefits credential. | FastAPI · UI · LLM | [open ↗](https://credential-issuance-review.demo.tanglement.ai) | [README](projects/credential-issuance-review/README.md) |
| 72 | **state-id-program-architect** | A senior engineer's first deliverable for a state digital identity program: checks design choices against statute, budget and schedule, finds the cheapest design that works, and briefs the director. | FastAPI · UI · LLM | [open ↗](https://state-id-program-architect.demo.tanglement.ai) | [README](projects/state-id-program-architect/README.md) |
| 73 | **database-reliability-advisor** | A reliability advisor for a database and cache fleet (PostgreSQL, MySQL and Redis, with primaries, replicas and Terraform-managed settings). | FastAPI · UI · LLM | [open ↗](https://database-reliability-advisor.demo.tanglement.ai) | [README](projects/database-reliability-advisor/README.md) |
| 74 | **datacenter-buildout-tracker** | A build-out tracker for three data-centre sites. | FastAPI · UI · LLM | [open ↗](https://datacenter-buildout-tracker.demo.tanglement.ai) | [README](projects/datacenter-buildout-tracker/README.md) |
| 75 | **datacenter-integration-copilot** | An integration copilot for the first week at a customer's data center. | FastAPI · UI · LLM | [open ↗](https://dc-copilot.demo.tanglement.ai) | [README](projects/datacenter-integration-copilot/README.md) |
| 76 | **debt-lawsuit-response-assistant** | A consumer who has just been served with a debt lawsuit has a short, strict deadline and little help. | FastAPI · UI · LLM | [open ↗](https://debt-lawsuit-response-assistant.demo.tanglement.ai) | [README](projects/debt-lawsuit-response-assistant/README.md) |
| 77 | **detection-engineering-agent** | A workbench for building a security detection and proving it works before it pages anyone. | FastAPI · UI · LLM | [open ↗](https://detection-engineering-agent.demo.tanglement.ai) | [README](projects/detection-engineering-agent/README.md) |
| 78 | **deterministic-workflow-agent** | An order-to-invoice process that an AI model cannot wander off. The model only decides the order of steps that code has already checked are allowed. Code owns permissions, retries, state and the human approval gate. | FastAPI · UI · LLM | [open ↗](https://deterministic-workflow-agent.demo.tanglement.ai) | [README](projects/deterministic-workflow-agent/README.md) |
| 78 | **pay-app-reconciliation-agent** | Checks a construction subcontractor's pay application against the budget, approved change orders, the ERP ledger and the lien waiver. Code does every calculation; the model maps vague line names among code-supplied candidates and writes a summary whose figures are checked; releasing over a finding needs a written reason and is audited. | FastAPI · UI · LLM | [open ↗](https://pay-app-reconciliation-agent.demo.tanglement.ai) | [README](projects/pay-app-reconciliation-agent/README.md) |
| 79 | **dev-environment-platform-ops** | Platform operations for an internal developer environment: Kubernetes workspaces built from Terraform templates, plus the pipeline that releases the product. | FastAPI · UI · LLM | [open ↗](https://dev-environment-platform-ops.demo.tanglement.ai) | [README](projects/dev-environment-platform-ops/README.md) |
| 80 | **edge-router-config-agent** | An alert fires on a global edge router. This agent finds the cause, proposes a routing change, and replays that change against the recorded traffic before anyone is asked to approve it. | FastAPI · UI · LLM | [open ↗](https://edge-router-config-agent.demo.tanglement.ai) | [README](projects/edge-router-config-agent/README.md) |
| 81 | **eligibility-classifier-lab** | An experiment bench for a regulated classification problem: does a product qualify for pretax health spending (HSA/FSA)? | FastAPI · UI · LLM | [open ↗](https://eligibility-classifier-lab.demo.tanglement.ai) | [README](projects/eligibility-classifier-lab/README.md) |
| 82 | **email-platform-incident-agent** | An on-call agent for an email-sending platform (API, queue, send workers, Postgres, two AWS regions, Terraform-managed settings). | FastAPI · UI · LLM | [open ↗](https://email-platform-incident-agent.demo.tanglement.ai) | [README](projects/email-platform-incident-agent/README.md) |
| 83 | **event-pipeline-reliability-agent** | An alert fires on a data pipeline: events are dropped, late or counted twice. | FastAPI · UI · LLM | [open ↗](https://event-pipeline-reliability-agent.demo.tanglement.ai) | [README](projects/event-pipeline-reliability-agent/README.md) |
| 84 | **fintech-security-baseline-agent** | The first thing a first security hire would build for a company that holds customers' money: a security baseline that collects its own evidence. | FastAPI · UI · LLM | [open ↗](https://fintech-security-baseline-agent.demo.tanglement.ai) | [README](projects/fintech-security-baseline-agent/README.md) |
| 85 | **fleet-bringup-console** | A console for bringing a fleet of bare-metal GPU servers online. | FastAPI · UI · LLM | [open ↗](https://fleet-bringup-console.demo.tanglement.ai) | [README](projects/fleet-bringup-console/README.md) |
| 86 | **gcp-foundation-review** | A review of a Google Cloud foundation: who can do what, what the network lets in, whether the production database can be recovered, whether Terraform matches reality, and how safely changes ship. | FastAPI · UI · LLM | [open ↗](https://gcp-foundation-review.demo.tanglement.ai) | [README](projects/gcp-foundation-review/README.md) |
| 87 | **gpu-cluster-incident-assistant** | When a multinode training job slows down or hangs, someone has to say where the fault is and who owns it: the customer's job, the platform's own configuration, or the hardware provider. | FastAPI · UI · LLM | [open ↗](https://gpu-cluster-incident-assistant.demo.tanglement.ai) | [README](projects/gpu-cluster-incident-assistant/README.md) |
| 88 | **helm-deployment-debug-agent** | A debugging assistant for a customer's failing Helm release. Paste the release's values file, the logs and the call notes. | FastAPI · UI · LLM | [open ↗](https://helm-deployment-debug-agent.demo.tanglement.ai) | [README](projects/helm-deployment-debug-agent/README.md) |
| 89 | **institutional-knowledge-eval-builder** | Takes an organisation's policy documents and turns them into something measurable. | FastAPI · UI · LLM | [open ↗](https://knowledge-eval-builder.demo.tanglement.ai) | [README](projects/institutional-knowledge-eval-builder/README.md) |
| 90 | **internal-ai-enablement-kit** | A governed catalogue of AI agent skills for a company's internal teams. A team asks for a skill, the system checks it against a set of golden test cases, and only a skill that passes gets in. | FastAPI · UI · LLM | [open ↗](https://internal-ai-enablement-kit.demo.tanglement.ai) | [README](projects/internal-ai-enablement-kit/README.md) |
| 91 | **investing-app-ai-explainer** | The backend slice of a consumer investing app, with one AI feature: a plain-English answer to "what happened to my money this month?" It runs on synthetic data for two fictional customers. | FastAPI · UI · LLM | [open ↗](https://investing-app-ai-explainer.demo.tanglement.ai) | [README](projects/investing-app-ai-explainer/README.md) |
| 92 | **library-assistant-rag** | A help assistant for a library's patrons. It answers questions from the library's own articles, shows which articles it used, and checks every number it states before you see it. It declines or hands off what it should not answer. | FastAPI · UI · LLM | [open ↗](https://library-assistant-rag.demo.tanglement.ai) | [README](projects/library-assistant-rag/README.md) |
| 93 | **llm-detection-response-pipeline** | A triage pipeline for corporate workspace security alerts. | FastAPI · UI · LLM | [open ↗](https://llm-detection-response-pipeline.demo.tanglement.ai) | [README](projects/llm-detection-response-pipeline/README.md) |
| 94 | **llm-eval-architecture** | The evaluation setup I would build first for a team shipping an LLM-backed clinical decision-support assistant: benchmark suites, a judge that has to prove itself, a runner that scales across candidate systems, and a gate that stops a release when a slice gets worse. | FastAPI · UI · LLM | [open ↗](https://llm-eval-architecture.demo.tanglement.ai) | [README](projects/llm-eval-architecture/README.md) |
| 95 | **llm-inference-router** | A router that sits in front of several language-model providers and decides, request by request, which one should answer: the cheapest one that is good enough at this kind of task, with a fallback when it fails. | FastAPI · UI · LLM | [open ↗](https://llm-inference-router.demo.tanglement.ai) | [README](projects/llm-inference-router/README.md) |
| 96 | **marketing-agent-approval-pipeline** | A marketing agent that does real work (research a topic, draft a post, check it against the brand rules, save it or publish it to a CMS) and keeps working week after week. | FastAPI · UI · LLM | [open ↗](https://marketing-agent-approval-pipeline.demo.tanglement.ai) | [README](projects/marketing-agent-approval-pipeline/README.md) |
| 97 | **metrics-support-expert-agent** | A customer writes in: their dashboard is slow, a graph has holes, memory keeps climbing, or every counter reads double. | FastAPI · UI · LLM | [open ↗](https://metrics-support-expert-agent.demo.tanglement.ai) | [README](projects/metrics-support-expert-agent/README.md) |
| 98 | **msp-ai-agent-platform** | An agent that works IT tickets for several customers of one IT provider, where each customer is a regulated business (a dental group, a credit union, a law firm). Every customer is its own tenant. | FastAPI · UI · LLM | [open ↗](https://msp-ai-agent-platform.demo.tanglement.ai) | [README](projects/msp-ai-agent-platform/README.md) |
| 99 | **multicloud-cell-provisioning-planner** | A change planner for a fleet of Kubernetes cells spread over AWS, GCP and Azure. | FastAPI · UI · LLM | [open ↗](https://multicloud-cell-provisioning-planner.demo.tanglement.ai) | [README](projects/multicloud-cell-provisioning-planner/README.md) |
| 100 | **multi-tenant-ai-platform-ops** | An AI on-call assistant for a multi-tenant platform. | FastAPI · UI · LLM | [open ↗](https://multi-tenant-ai-platform-ops.demo.tanglement.ai) | [README](projects/multi-tenant-ai-platform-ops/README.md) |
| 101 | **multitenant-cluster-planner** | A design review for a shared GPU Kubernetes cluster that hosts eight tenants. | FastAPI · UI · LLM | [open ↗](https://multitenant-cluster-planner.demo.tanglement.ai) | [README](projects/multitenant-cluster-planner/README.md) |
| 102 | **network-config-review-agent** | A reviewer for the networking setup of one Kubernetes node: its routes, its iptables rules and its conntrack settings. | FastAPI · UI · LLM | [open ↗](https://network-config-review-agent.demo.tanglement.ai) | [README](projects/network-config-review-agent/README.md) |
| 103 | **notification-delivery-reliability-agent** | A notification went out late or never arrived. This agent finds out why, and shows every step of its working. | FastAPI · UI · LLM | [open ↗](https://notification-delivery-reliability-agent.demo.tanglement.ai) | [README](projects/notification-delivery-reliability-agent/README.md) |
| 104 | **provider-onboarding-conformance** | A workbench for the supply side of a model router: taking a new inference provider live on launch day. | FastAPI · UI · LLM | [open ↗](https://provider-onboarding-conformance.demo.tanglement.ai) | [README](projects/provider-onboarding-conformance/README.md) |
| 105 | **rapid-prototype-ai-app-kit** | A fast-start kit for the first week of a client engagement. | FastAPI · UI · LLM | [open ↗](https://app-kit.demo.tanglement.ai) | [README](projects/rapid-prototype-ai-app-kit/README.md) |
| 106 | **reliability-triage-agent** | An on-call agent for a multi-cell workflow-engine cloud. | FastAPI · UI · LLM | [open ↗](https://reliability-triage-agent.demo.tanglement.ai) | [README](projects/reliability-triage-agent/README.md) |
| 107 | **security-questionnaire-agent** | Answers customer security questionnaires from a company's own policies. Every answer points to the exact sentence it came from. | FastAPI · UI · LLM | [open ↗](https://security-questionnaire-agent.demo.tanglement.ai) | [README](projects/security-questionnaire-agent/README.md) |
| 108 | **self-healing-scraper-agent** | A scraping agent for finance pages that looks after its own extractors. | FastAPI · UI · LLM | [open ↗](https://self-healing-scraper-agent.demo.tanglement.ai) | [README](projects/self-healing-scraper-agent/README.md) |
| 109 | **serverless-gpu-console** | A console for serverless GPU endpoints. You deploy a sample endpoint, call it, watch cold starts and cost, and ask an AI advisor to suggest worker and idle-timeout settings from the endpoint's own usage. | FastAPI · UI · LLM | [open ↗](https://serverless-gpu-console.demo.tanglement.ai) | [README](projects/serverless-gpu-console/README.md) |
| 110 | **stablecoin-security-triage** | A security triage workbench for a regulated stablecoin custody and payments platform. | Go · UI · LLM | [open ↗](https://stablecoin-security-triage.demo.tanglement.ai) | [README](projects/stablecoin-security-triage/README.md) |
| 111 | **terraform-policy-review-agent** | A reviewer for Terraform plans that span AWS and Azure. It reads a plan, checks it against policy rules, shows what each fix would touch, and lets a person approve or refuse it. | FastAPI · UI · LLM | [open ↗](https://terraform-policy-review-agent.demo.tanglement.ai) | [README](projects/terraform-policy-review-agent/README.md) |
| 112 | **test-farm-orchestrator** | A simulated farm that runs thousands of browser, iOS-simulator and Android-emulator tests in parallel. | FastAPI · UI · LLM | [open ↗](https://test-farm-orchestrator.demo.tanglement.ai) | [README](projects/test-farm-orchestrator/README.md) |
| 113 | **training-storage-advisor** | A storage advisor for AI training clusters. It reads how datasets and checkpoints are used, finds what is wasting GPU time or money, and proposes the change with the exact numbers, a diff, and a safety check. | FastAPI · UI · LLM | [open ↗](https://training-storage-advisor.demo.tanglement.ai) | [README](projects/training-storage-advisor/README.md) |
| 114 | **vector-search-support-agent** | A customer says their search is slow, or returns too little, or ranks the wrong things. | FastAPI · UI · LLM | [open ↗](https://vector-search-support-agent.demo.tanglement.ai) | [README](projects/vector-search-support-agent/README.md) |
| 115 | **video-story-architecture-review** | A working architecture review of an invented AI video startup. | FastAPI · UI · LLM | [open ↗](https://video-story-architecture-review.demo.tanglement.ai) | [README](projects/video-story-architecture-review/README.md) |
| 116 | **voice-agent-rl-environment** | A training environment for phone-support agents, built from synthetic recorded calls. | FastAPI · UI · LLM | [open ↗](https://voice-agent-rl-environment.demo.tanglement.ai) | [README](projects/voice-agent-rl-environment/README.md) |
| 117 | **voice-assistant-tool-agent** | A personal assistant agent that gets things done through tools, and the controls that make that safe to ship: tool access limited per session, a person approves anything that spends money or sends mail, hostile text hidden inside a document is stopped before the model reads it, one user can never reach another's data, and a run that crashes finishes without doing anything twice. | FastAPI · UI · LLM | [open ↗](https://voice-assistant-tool-agent.demo.tanglement.ai) | [README](projects/voice-assistant-tool-agent/README.md) |
| 118 | **wealth-advisor-planning-agent** | A planning agent for wealth advisors, built so you can see what stops it from doing harm. It answers planning, tax and estate questions about synthetic households by calling tools into a ledger and a rules table, pulls a custodian statement by driving a web portal, holds risky actions for a human, and survives being killed mid-run. | FastAPI · UI · LLM | [open ↗](https://wealth-advisor-planning-agent.demo.tanglement.ai) | [README](projects/wealth-advisor-planning-agent/README.md) |
| 119 | **zero-trust-access-explainer** | A design assistant for replacing a flat VPN with per-resource, identity- and device-checked access. Give it a customer's users, devices, applications and a month of observed VPN sessions. | FastAPI · UI · LLM | [open ↗](https://zero-trust-access-explainer.demo.tanglement.ai) | [README](projects/zero-trust-access-explainer/README.md) |
| 120 | **enterprise-network-design-sizer** | Discovery-call notes and floor plans to a sized, validated network design: requirements and risks citing their note lines, AP and switch bill of materials, EVPN-VXLAN sketch, quote summary, validators that block a design with overlapping subnets until the fix is applied |
| 121 | **observability-investigation-agent** | An alert fires. This agent finds out why, and shows every step of its working. | FastAPI · UI · LLM | [open ↗](https://observability-investigation-agent.demo.tanglement.ai) | [README](projects/observability-investigation-agent/README.md) |
| 122 | **board-governance-rls-demo** | Governance workspace for nonprofit boards: per-organisation data isolation, one-time-code login, a tamper-evident audit log, and AI minutes whose action items cite the source line. | FastAPI · UI · LLM | [open ↗](https://board-governance-rls-demo.demo.tanglement.ai) | [README](projects/board-governance-rls-demo/README.md) |
| 123 | **gpu-node-qualifier** | A qualification advisor for bare-metal GPU clusters. | FastAPI · UI · LLM | [open ↗](https://gpu-node-qualifier.demo.tanglement.ai) | [README](projects/gpu-node-qualifier/README.md) |
| 124 | **network-rollout-planner** | A planner for rolling a private mesh network out at a new customer. | FastAPI · UI · LLM | [open ↗](https://network-rollout-planner.demo.tanglement.ai) | [README](projects/network-rollout-planner/README.md) |
| 125 | **infrastructure-identity-rollout-assistant** | A rollout assistant for moving a company's servers, Kubernetes clusters and databases from shared passwords and static SSH keys to short-lived certificates tied to single sign-on. | FastAPI · UI · LLM | [open ↗](https://infrastructure-identity-rollout-assistant.demo.tanglement.ai) | [README](projects/infrastructure-identity-rollout-assistant/README.md) |
| 126 | **ci-workload-engagement-kit** | Turns a customer's CI queue inventory and recorded pipeline runs into a scoped engagement: gaps, exit criteria, validated pipeline files and a replayed before/after. | FastAPI · UI · LLM | [open ↗](https://ci-workload-engagement-kit.demo.tanglement.ai) | [README](projects/ci-workload-engagement-kit/README.md) |
| 127 | **permission-service-reliability** | An incident console for a permission service: the kind of system that answers "can this user do this?" for every request a product makes, so when it is slow or wrong everything above it is. | FastAPI · UI · LLM | [open ↗](https://permission-service-reliability.demo.tanglement.ai) | [README](projects/permission-service-reliability/README.md) |
| 128 | **regulatory-review-copilot** | A working slice of a regulatory-document review tool: load a bundle of drug-development documents, pull out key terms, and answer questions where every answer points to the exact page and characters it came from. | FastAPI · UI · LLM | [open ↗](https://regulatory-review-copilot.demo.tanglement.ai) | [README](projects/regulatory-review-copilot/README.md) |
| 129 | **lab-agent-eval-bench** | A small simulated lab bench for testing AI agents on multi-step instrument work, and for turning their mistakes into training data. | FastAPI · UI · LLM | [open ↗](https://lab-agent-eval-bench.demo.tanglement.ai) | [README](projects/lab-agent-eval-bench/README.md) |
| 130 | **facility-telemetry-copilot** | An operations copilot for a data-centre site that is being commissioned and run. | FastAPI · UI · LLM | [open ↗](https://facility-telemetry-copilot.demo.tanglement.ai) | [README](projects/facility-telemetry-copilot/README.md) |
| 131 | **process-to-bpmn-deployment-desk** | Describe a business process in plain words, get executable BPMN, run it against a simulated legacy system, and watch a broken connector get diagnosed and fixed behind a human approval. | FastAPI · UI · LLM | [open ↗](https://process-to-bpmn-deployment-desk.demo.tanglement.ai) | [README](projects/process-to-bpmn-deployment-desk/README.md) |
| 132 | **llm-feature-platform** | Prompt registry, eval gate and per-tenant cost metering for one LLM feature: a new prompt is promoted only if it passes labelled cases, and every call is metered against a tenant budget. | FastAPI · UI · LLM | [open ↗](https://llm-feature-platform.demo.tanglement.ai) | [README](projects/llm-feature-platform/README.md) |
| 133 | **endpoint-alert-triage-desk** | Scores EDR-style laptop alerts from context, contains with approval, and rolls device policy out in rings with automatic rollback. | FastAPI · UI · LLM | [open ↗](https://endpoint-alert-triage-desk.demo.tanglement.ai) | [README](projects/endpoint-alert-triage-desk/README.md) |
| 134 | **ai-compliance-gap-assessor** | Turns a proposed product change, including an AI feature, into a gap assessment across SOC 2, ISO 27001, ISO 42001, HIPAA, PCI DSS and AIUC-1 domains, with evidence status, cited model drafts and reviewer sign-off. | FastAPI · UI · LLM | [open ↗](https://ai-compliance-gap-assessor.demo.tanglement.ai) | [README](projects/ai-compliance-gap-assessor/README.md) |
| 135 | **agent-integration-sandbox** | An agent that calls a mock multi-tenant REST and SOAP dealer backend through typed tools, with approval-gated writes, rollback, per-call traces and cost, and an eval gate. | FastAPI · UI · LLM | [open ↗](https://agent-integration-sandbox.demo.tanglement.ai) | [README](projects/agent-integration-sandbox/README.md) |
| 136 | **infra-strategy-advisor** | Platform strategy workbench for a multi-cluster Kubernetes fleet: error budgets, dollar cost levers, gated upgrade waves and identity findings feed a weight-ranked roadmap; the model drafts the design-doc recommendation and code rejects any number or citation not in the facts; incident diagnosis agent with approver-gated simulated fixes |
| 137 | **siem-pilot-workbench** | Onboard raw security logs from three tools, draft and test a detection from a threat report, and preview the pull request. | FastAPI · UI · LLM | [open ↗](https://siem-pilot-workbench.demo.tanglement.ai) | [README](projects/siem-pilot-workbench/README.md) |
| 138 | **k8s-gitops-incident-copilot** | An SLO alert fires on a two-cloud Kubernetes platform. The tool removes secrets, finds the one Git or Terraform change that explains it, shows the evidence, and proposes steps that a person must approve. | FastAPI · UI · LLM | [open ↗](https://k8s-gitops-incident-copilot.demo.tanglement.ai) | [README](projects/k8s-gitops-incident-copilot/README.md) |
| 139 | **fleet-patch-rollout-verifier** | Staged patch rollout with independent verification and KSI-style evidence for a GovCloud-style fleet. | FastAPI · UI · LLM | [open ↗](https://fleet-patch-rollout-verifier.demo.tanglement.ai) | [README](projects/fleet-patch-rollout-verifier/README.md) |
| 140 | **process-to-bpmn-improvement-loop** | Describe a business process in plain English and get checked BPMN 2.0, then mine a production log, approve each proposed change and see the gain measured by replay. | FastAPI · UI · LLM | [open ↗](https://process-to-bpmn-improvement-loop.demo.tanglement.ai) | [README](projects/process-to-bpmn-improvement-loop/README.md) |
| 141 | **agent-change-landing-gate** | Landing gate for agent-written changes to a Go monorepo: builds checked in two environments, SBOM, signed attestation, risk lanes. | FastAPI · UI · LLM | [open ↗](https://agent-change-landing-gate.demo.tanglement.ai) | [README](projects/agent-change-landing-gate/README.md) |
| 142 | **windows-patch-rollout-guardian** | Checks whether a Windows patch release is really healthy: management-console status against endpoint-agent state, ring gates as policy, a linted fleet query assistant and guarded remediation. | FastAPI · UI · LLM | [open ↗](https://windows-patch-rollout-guardian.demo.tanglement.ai) | [README](projects/windows-patch-rollout-guardian/README.md) |
| 143 | **endpoint-fleet-migration-planner** | Endpoint fleet migration planner: fleet health that separates silent from healthy devices, osquery policy lint with a real dry run, config drift and recovery, phased rollout with pause gates, and a model that drafts policies and explains devices under code checks. |
| 144 | **perf-test-self-service-kit** | Self-service performance testing: a k6 test and CI job from a plain-English description, and run analysis against each service's own baseline. | FastAPI · UI · LLM | [open ↗](https://perf-test-self-service-kit.demo.tanglement.ai) | [README](projects/perf-test-self-service-kit/README.md) |
| 145 | **security-issues-triage-desk** | A security issues board run like a program: rubric triage with a due date, an analysis gate before handoff, escalation triggers, duplicate and missing-owner checks, cloud guardrail candidates and a monthly rollup. | FastAPI · UI · LLM | [open ↗](https://security-issues-triage-desk.demo.tanglement.ai) | [README](projects/security-issues-triage-desk/README.md) |
| 146 | **object-storage-workload-validator** | Turns a customer's storage workload brief into a sized plan, runs written pass/fail criteria with boto3 against a live S3-compatible endpoint, and writes up product gaps as evidence. | FastAPI · UI · LLM | [open ↗](https://object-storage-workload-validator.demo.tanglement.ai) | [README](projects/object-storage-workload-validator/README.md) |
| 147 | **grc-controls-as-code-pipeline** | Continuous control testing for a delivery pipeline: tests mapped to SOC 2, ISO 27001, PCI DSS, HIPAA and NIST 800-53 with a FedRAMP view, a CI gate with expiring waivers, and checked AI drafts for fix notes and customer questionnaires. | FastAPI · UI · LLM | [open ↗](https://grc-controls-as-code-pipeline.demo.tanglement.ai) | [README](projects/grc-controls-as-code-pipeline/README.md) |
| 148 | **windows-baseline-evidence-agent** | Checks a Windows host's posture export against a 13-control baseline mapped to SOC 2, GDPR and CCPA, with model-drafted PowerShell fixes vetted by a script guard and approved by a reviewer. | FastAPI · UI · LLM | [open ↗](https://windows-baseline-evidence-agent.demo.tanglement.ai) | [README](projects/windows-baseline-evidence-agent/README.md) |
| 149 | **chaos-experiment-postmortem-lab** | Chaos-engineering lab for a hybrid cloud and on-prem service: fault simulator, SLO burn-rate abort guard, GitOps experiment manifests, fix what-if re-runs and blameless postmortems | FastAPI · LLM | [open ↗](https://chaos-experiment-postmortem-lab.demo.tanglement.ai) | [README](projects/chaos-experiment-postmortem-lab/README.md) |
| 150 | **student-data-aws-guardrails** | Security guardrails as code for an AWS estate holding student records: seven policy rules, a findings dashboard, drift report, fix-PR options behind a blast-radius gate and an environment pipeline that rolls back a bad apply. | FastAPI · UI · LLM | [open ↗](https://student-data-aws-guardrails.demo.tanglement.ai) | [README](projects/student-data-aws-guardrails/README.md) |
| 151 | **customer-ai-reference-deployment** | A support assistant built for production review: answers only from documents the caller's role may read, tools held to written limits, an audit log, and a scorecard that decides whether it may launch. | FastAPI · UI · LLM | [open ↗](https://customer-ai-reference-deployment.demo.tanglement.ai) | [README](projects/customer-ai-reference-deployment/README.md) |
| 152 | **pitr-recovery-drill-desk** | PostgreSQL point-in-time-recovery drill desk: picks the base backup, proves the WAL chain, prices the restore against the recovery objective, and validates model-written notes and settings proposals. | FastAPI · UI · LLM | [open ↗](https://pitr-recovery-drill-desk.demo.tanglement.ai) | [README](projects/pitr-recovery-drill-desk/README.md) |
| 153 | **rollout-fleet-scheduler** | Scheduler simulation for RL-style rollouts on preemptible GPU workers: retries, checkpoint resume, autoscaling, hedged stragglers, a cost dashboard and an LLM advisor whose pick is checked by code. | FastAPI · UI · LLM | [open ↗](https://rollout-fleet-scheduler.demo.tanglement.ai) | [README](projects/rollout-fleet-scheduler/README.md) |
| 154 | **agent-swarm-map-reduce-lab** | Agent swarm over a 6,300-line expense ledger: shard, fan out, vote, verify and stop early, scored for precision, recall and cost per true finding, with a real model adjudicating disputed findings. | FastAPI · UI · LLM | [open ↗](https://agent-swarm-map-reduce-lab.demo.tanglement.ai) | [README](projects/agent-swarm-map-reduce-lab/README.md) |
| 155 | **bot-traffic-campaign-detector** | Find coordinated bot accounts in platform traffic, see which signals survive when attackers adapt, and approve bounded enforcement. | FastAPI · SQL · graph · LLM | [open ↗](https://bot-traffic-campaign-detector.demo.tanglement.ai) | [README](projects/bot-traffic-campaign-detector/README.md) |
| 156 | **inference-platform-onboarding-desk** | Customer onboarding for a GPU inference platform: explainable fraud signals, Kubernetes tenant quota manifests, and GPU host admission checks, with model-read use cases verified by quoted evidence. | FastAPI · UI · LLM | [open ↗](https://inference-platform-onboarding-desk.demo.tanglement.ai) | [README](projects/inference-platform-onboarding-desk/README.md) |
| 157 | **device-trust-gate-desk** | A single sign-on gate decided by laptop health from Jamf and Intune: a scan with a second-pass verifier, approval-gated remediation tickets with deadlines and control ids, an enforcement simulation and the policy as Okta Terraform. | FastAPI · UI · LLM | [open ↗](https://device-trust-gate-desk.demo.tanglement.ai) | [README](projects/device-trust-gate-desk/README.md) |
| 158 | **audit-evidence-drift-monitor** | Weekly cloud evidence tested against SOC 2, ISO 27001 and FedRAMP controls: drift grouped by cause, expiring evidence, and auditor requests answered from the evidence. | FastAPI · UI · LLM | [open ↗](https://audit-evidence-drift-monitor.demo.tanglement.ai) | [README](projects/audit-evidence-drift-monitor/README.md) |
| 159 | **student-data-aws-security-baseline** | AWS security baseline for a student-data platform: a validated Terraform module, policy-as-code findings with fix pull requests behind a blast-radius gate, a PR gate, a threat-model helper and an injection probe on a teacher-facing AI assistant. | FastAPI · UI · LLM · Terraform | [open ↗](https://student-data-aws-security-baseline.demo.tanglement.ai) | [README](projects/student-data-aws-security-baseline/README.md) |
| 160 | **azure-bicep-walkthrough-kit** | Paste an Azure Bicep template and get the Portal click path for each resource, a security and access review that cites the line, troubleshooting, and graded demonstration records for training AI. | FastAPI · UI · LLM | [open ↗](https://azure-bicep-walkthrough-kit.demo.tanglement.ai) | [README](projects/azure-bicep-walkthrough-kit/README.md) |
| 161 | **vpc-intent-reconciler** | A multi-tenant VPC control plane in Go: intent vs fabric drift plan, blocked unsafe peerings and BGP prefixes, plain-English changes checked by a validator. | Go · UI · LLM | [open ↗](https://vpc-intent-reconciler.demo.tanglement.ai) | [README](projects/vpc-intent-reconciler/README.md) |
| 162 | **paved-road-service-scaffolder** | A self-service platform tool that turns a plain-English service request into a checked spec, least-privilege Terraform, SLO alerts, a staging-then-prod pipeline and a cost estimate, and waits for a named approver. | FastAPI · UI · LLM | [open ↗](https://paved-road-service-scaffolder.demo.tanglement.ai) | [README](projects/paved-road-service-scaffolder/README.md) |
| 163 | **selfhost-trace-stack-doctor** | Audit a self-hosted LLM-trace stack's compose file, patch and re-check it, confirm which log errors the config explains, and plan workers, storage, autoscaling and alerts for ten times the traffic. | FastAPI · YAML · Terraform · LLM | [open ↗](https://selfhost-trace-stack-doctor.demo.tanglement.ai) | [README](projects/selfhost-trace-stack-doctor/README.md) |
| 164 | **airgapped-llm-ops-desk** | Self-hosted LLM operations desk for an air-gapped site: project-scoped document search with hidden-instruction quarantine, GPU fleet diagnosis, GGUF memory sizing, XSD-validated XML ingest, all behind an MCP server. | FastAPI · MCP · UI · LLM | [open ↗](https://airgapped-llm-ops-desk.demo.tanglement.ai) | [README](projects/airgapped-llm-ops-desk/README.md) |
| 165 | **vector-db-fleet-incident-desk** | A burst of alerts hits a three-cloud fleet of vector-database clusters. The tool groups them into the few real incidents, mines the logs, names the failing component, counts affected tenants, and drafts the RCA; fixes are gated. | FastAPI · UI · LLM | [open ↗](https://vector-db-fleet-incident-desk.demo.tanglement.ai) | [README](projects/vector-db-fleet-incident-desk/README.md) |
| 166 | **soc-pilot-deployment-desk** | Review a customer's locked-down network for an AI alert-triage pilot, size it, triage SIEM-shaped alerts with case timelines, and monitor for input drift. | FastAPI · UI · LLM | [open ↗](https://soc-pilot-deployment-desk.demo.tanglement.ai) | [README](projects/soc-pilot-deployment-desk/README.md) |
| 167 | **agent-runtime-isolation-planner** | Untrusted agent code scheduled like a serverless platform would: a scan sets gVisor, Firecracker or refusal, a cold-start model compares snapshotters, placement picks a region, and a launch spec comes out; the model advises and cannot change the tier. | Go · UI · LLM | [open ↗](https://agent-runtime-isolation-planner.demo.tanglement.ai) | [README](projects/agent-runtime-isolation-planner/README.md) |
| 168 | **managed-cluster-lifecycle-controller** | Managed Kubernetes control plane: a reconcile loop (spec, status, finalizers) with fleet capacity, rolling upgrades that block safely, and an AI operator agent that proposes dry-run-checked changes but cannot approve, apply or delete. | FastAPI · UI · LLM | [open ↗](https://managed-cluster-lifecycle-controller.demo.tanglement.ai) | [README](projects/managed-cluster-lifecycle-controller/README.md) |
| 169 | **realtime-media-posture-desk** | Security posture for a two-region media platform with customer voice agents: policy-as-code findings with fix deadlines by impact, gated fix PRs with blast-radius checks, a PCI-DSS and ISO 27001 evidence pack, and a spoken prompt-injection probe tied to the account's IAM scope. | FastAPI · UI · LLM | [open ↗](https://realtime-media-posture-desk.demo.tanglement.ai) | [README](projects/realtime-media-posture-desk/README.md) |
| 170 | **outage-replay-pilot-workbench** | Replays a seeded outage through a root-cause agent with checkable log, span and change ids, abstains when a change feed is missing, and scopes a customer pilot from the tools they run. | FastAPI · UI · LLM | [open ↗](https://outage-replay-pilot-workbench.demo.tanglement.ai) | [README](projects/outage-replay-pilot-workbench/README.md) |
| 171 | **aws-console-walkthrough-lab** | Walks a seeded AWS fault (EC2, S3, IAM or VPC) to its root cause with tested checks, proves the fix on a copy of the account, and writes the console click path, CLI, Terraform and a validated training record. | FastAPI · UI · LLM | [open ↗](https://aws-console-walkthrough-lab.demo.tanglement.ai) | [README](projects/aws-console-walkthrough-lab/README.md) |
| 172 | **headless-erp-workflow-scoper** | Customer ask to workflow rules: a model proposes, code validates every rule against the text, rules run on synthetic orders through a GraphQL API; asks questions it cannot answer; per-action eval | TypeScript · Node · GraphQL · LLM | [open ↗](https://headless-erp-workflow-scoper.demo.tanglement.ai) | [README](projects/headless-erp-workflow-scoper/README.md) |
| 173 | **gateway-account-rollout-desk** | Account desk for an AI gateway proxy: churn-risk score from named signals, config audit into a rollout checklist, tickets tied to the failing check, quote-checked model ticket reading and a number-grounded customer update. | FastAPI · UI · LLM | [open ↗](https://gateway-account-rollout-desk.demo.tanglement.ai) | [README](projects/gateway-account-rollout-desk/README.md) |
| 174 | **durable-runtime-fleet-lab** | Journaled tenant-onboarding workflows that survive a pod kill with replay and idempotency keys, versus naive retry that leaks; SLO and burn-rate panel; checked on-call copilot. | Go · UI · LLM | [open ↗](https://durable-runtime-fleet-lab.demo.tanglement.ai) | [README](projects/durable-runtime-fleet-lab/README.md) |
| 175 | **secure-delivery-policy-desk** | Runs delivery-security checks as a product: coverage map, report-only to block rollout simulated on recorded builds, push protection, time-boxed exceptions, dependency fix PRs that cannot weaken the pipeline, and metrics. | FastAPI · UI · LLM | [open ↗](https://secure-delivery-policy-desk.demo.tanglement.ai) | [README](projects/secure-delivery-policy-desk/README.md) |
| 176 | **robot-recording-ingest-desk** | Five messy robot sensor exports profiled for timestamp unit, rate, gaps, duplicates and ordering, planned onto one timeline with a generated Rerun SDK script and a dry run, with model-drafted customer questions checked by code. | FastAPI · UI · LLM | [open ↗](https://robot-recording-ingest-desk.demo.tanglement.ai) | [README](projects/robot-recording-ingest-desk/README.md) |
| 177 | **inference-operator-reconciler** | A control loop for vLLM serving on a synthetic GPU fleet: sizes the KV cache, gang-schedules tensor-parallel groups, enforces tenant quotas, recovers from a lost node, and ranks fixes that were each dry-run first. A model drafts the spec from plain English and its output is checked. | FastAPI · UI · LLM | [open ↗](https://inference-operator-reconciler.demo.tanglement.ai) | [README](projects/inference-operator-reconciler/README.md) |
| 178 | **key-service-design-review** | Reviews a key-management or signing service RFC with 18 weighted checks, returns ship or hold, the sign-offs needed and questions for the author, and flags RFC claims the design contradicts. | FastAPI · UI · LLM | [open ↗](https://key-service-design-review.demo.tanglement.ai) | [README](projects/key-service-design-review/README.md) |
| 179 | **platform-scale-planning-desk** | Growth planning for a platform team: months-to-limit per hard limit, six-month demand and hiring triggers, vendor spend and margin, uptime from merged incidents, with model drafts checked against cited facts |
| 180 | **merchant-integration-scoping-desk** | Merchant integration scoping: reads a merchant email, replays payment webhooks against an order state machine, and plans the go-live in working days, with model-read fields verified by quote. | FastAPI · UI · LLM | [open ↗](https://merchant-integration-scoping-desk.demo.tanglement.ai) | [README](projects/merchant-integration-scoping-desk/README.md) |
| 181 | **team-agent-leverage-review** | Weekly review for a team using coding agents: time saved per engineer with rework counted, claim vs measurement, abstains on thin data, and 1:1 briefs a model words but code checks. | FastAPI · UI · LLM | [open ↗](https://team-agent-leverage-review.demo.tanglement.ai) | [README](projects/team-agent-leverage-review/README.md) |
| 182 | **supply-chain-policy-rollout-kit** | Customer rollout for a dependency-risk scanner: manifest scan, alert tuning scored against hand-labelled outcomes, plain-English custom rules (model draft, code-validated, dry-run, approval gate), signed webhook and a generated playbook. | FastAPI, Python 3.11 | [open ↗](https://supply-chain-policy-rollout-kit.demo.tanglement.ai) | [README](projects/supply-chain-policy-rollout-kit/README.md) |
| 183 | **order-agent-harness** | Multi-agent order intake: an email or spreadsheet order goes through five agents that call six MCP tool servers behind one gate (tool scopes, schema checks, injection quarantine, manager-only approval of held orders, audit trace), with a 20-case eval where removing any guardrail fails the gate. | FastAPI, MCP, UI, LLM | [open ↗](https://order-agent-harness.demo.tanglement.ai) | [README](projects/order-agent-harness/README.md) |
| 184 | **canary-release-judge** | Release gate for an LLM-backed service: canary against baseline, statistical promote/hold/rollback verdict that does not blame the canary for a traffic surge, rollback runbook, model-written change record, human approval and audit. | [live](https://canary-release-judge.demo.tanglement.ai) | [README](projects/canary-release-judge/README.md) |
| 185 | **time-entry-pipeline** | A lawyer's day of raw activity becomes reviewable six-minute time entries: code attributes matters and rounds, a model words each entry and a checker rejects ungrounded text, ambiguous events go to review, labelled eval with a regression gate. | FastAPI, Python 3.11 | [open ↗](https://time-entry-pipeline.demo.tanglement.ai) | [README](projects/time-entry-pipeline/README.md) |
| 186 | **bank-release-safety-desk** | Release desk for a bank-facing platform: a plain-English change is gated by release rules, planned as a ringed rollout from the month's error budget, rehearsed against a big-bang release, and recorded as SOC 2 change evidence behind a named approver. | FastAPI · UI · LLM | [open ↗](https://bank-release-safety-desk.demo.tanglement.ai) | [README](projects/bank-release-safety-desk/README.md) |
| 187 | **site-alarm-ticket-triage** | Multi-site alarm storm to root-cause tickets with SLA clocks and a checked model sentence. | FastAPI · UI · LLM | [open ↗](https://site-alarm-ticket-triage.demo.tanglement.ai) | [README](projects/site-alarm-ticket-triage/README.md) |
| 188 | **multicloud-reference-environment-builder** | Turns a client brief into the same service on EKS, GKE and AKS: Terraform, Helm values per cloud, an Argo CD file, cost and uptime checks. | FastAPI · UI · LLM | [open ↗](https://multicloud-reference-environment-builder.demo.tanglement.ai) | [README](projects/multicloud-reference-environment-builder/README.md) |
| 189 | **supervised-security-agent-console** | Supervised security agent for a simulated shop (web, cloud, AI assistant): read-only recon runs alone, active probes wait for human approval, scope guard in code, every candidate re-tested, severity by reach and impact; eval against hand labels. | TypeScript · Node · LLM | [open ↗](https://supervised-security-agent-console.demo.tanglement.ai) | [README](projects/supervised-security-agent-console/README.md) |
| 190 | **prototype-ab-significance-lab** | Two prototypes of one labelling job scored on the same cases: paired exact test, interval on the gap, cases needed to be sure, a model variant labelled by tier, and an A/A check of the test itself. | [live](https://prototype-ab-significance-lab.demo.tanglement.ai) | [README](projects/prototype-ab-significance-lab/README.md) |
| 191 | **azure-customer-stamp-auditor** | Audits a fleet of per-customer Azure environments for shared keys, public data stores, standing owners, long-lived pipeline secrets and recovery gaps, stamps a new isolated customer with Terraform, and drills a regional failover against RTO and RPO. | FastAPI · UI · LLM | [open ↗](https://azure-customer-stamp-auditor.demo.tanglement.ai) | [README](projects/azure-customer-stamp-auditor/README.md) |
| 192 | **mcp-fleet-control-plane** | Places tenant MCP servers across nodes in three zones, recovers from node and zone loss moving only what it must, and has a model propose one fix that code simulates and approves before it is applied; exports Nomad jobs and Terraform (Go). | Go · UI · LLM | [open ↗](https://mcp-fleet-control-plane.demo.tanglement.ai) | [README](projects/mcp-fleet-control-plane/README.md) |
| 193 | **[biotech-filing-alert-desk](https://biotech-filing-alert-desk.demo.tanglement.ai)** | Therapeutics news in, ranked alerts out: point-in-time entity resolution that abstains on shared names, span-verified trial fields, duplicate filings folded, a live stream, an eval gate and an MCP endpoint, with model notes labelled by tier. | [projects/biotech-filing-alert-desk](projects/biotech-filing-alert-desk) |
| 194 | **pod-health-review-desk** | An engineering manager's weekly desk for one pod: a delivery-risk scan with a second-pass verifier, an escalation update whose numbers and cited items are checked by code, review paragraphs where every claim must cite evidence, and a confidence-interval gate for a model change. | FastAPI · UI · LLM | [open ↗](https://pod-health-review-desk.demo.tanglement.ai) | [README](projects/pod-health-review-desk/README.md) |
| 195 | **travel-supplier-feed-onboarding** | Supplier commission statements in three shapes: the model proposes the column mapping, code rejects invented columns, a person edits, then an idempotent import with line-level rejects and a reconcile-or-hold check against the supplier's total; the finance note's numbers are code-checked. | Rails · Hotwire · LLM | [open ↗](https://travel-supplier-feed-onboarding.demo.tanglement.ai) | [README](projects/travel-supplier-feed-onboarding/README.md) |
| 196 | **[bitemporal-market-data-lake](https://bitemporal-market-data-lake.demo.tanglement.ai)** | Point-in-time market-data lake: vendor feeds that arrive late, get restated, change columns and fail; as-of SQL with lineage, split and delisting handling, and an AI query planner whose plans and numbers are checked by code, with a role gate for agents. |
| 197 | **gpu-npi-fleet-health** | Qualifies new GPUs against a baseline learned from known-good units and watches the fleet for drift. | FastAPI · UI · LLM | [open ↗](https://gpu-npi-fleet-health.demo.tanglement.ai) | [README](projects/gpu-npi-fleet-health/README.md) |
| 198 | **draw-request-work-verifier** | Checks a construction loan draw request against the inspector's free-text field report. Code reads percents and fractions and computes every amount; the model only buckets vague wording into a fixed list; releasing over a block needs a written reason and is audited. React front end, SQL ledger. | React · FastAPI · LLM | [open ↗](https://draw-request-work-verifier.demo.tanglement.ai) | [README](projects/draw-request-work-verifier/README.md) |
| 199 | **inbox-action-agent** | Email inbox agent: code classifies mail, model drafts replies checked by code, allowlisted CRM/Slack/GitHub/calendar plans run after approval, injected instructions blocked, crash-safe resume, eval table | Go · HTMX · SQLite · LLM | [open ↗](https://inbox-action-agent.demo.tanglement.ai) | [README](projects/inbox-action-agent/README.md) |
| 200 | **tenant-query-latency-planner** | Multi-tenant query pool planner: finds the cheapest quota, scaling or burst-cap change that keeps every tenant inside its p99 target, checks it with an independent simulation, and applies it only after approval. | FastAPI · UI · LLM | [open ↗](https://tenant-query-latency-planner.demo.tanglement.ai) | [README](projects/tenant-query-latency-planner/README.md) |
| 201 | **market-feed-fanout-replay-lab** | A WebSocket market-data feed with sequence numbers, replay after a gap and a latency dashboard, plus plain-English questions that a model turns into validated feed queries. | FastAPI · WebSocket · Vue · LLM | [open ↗](https://market-feed-fanout-replay-lab.demo.tanglement.ai) | [README](projects/market-feed-fanout-replay-lab/README.md) |
| 202 | **multi-site-ops-metrics-chat** | Operations questions over a 65-practice, 8-state group in plain language: a model picks a metric from a curated list, code validates it and runs the query, and any ask for individual patients is refused before a model sees it. | FastAPI · UI · LLM | [open ↗](https://multi-site-ops-metrics-chat.demo.tanglement.ai) | [README](projects/multi-site-ops-metrics-chat/README.md) |
| 203 | **film-render-budget-planner** | Plan a whole AI film against a credit budget and a deadline: a model splits the story into shots, code picks a video model and tier per shot with retries priced in, schedules the render queue and says plainly when budget or deadline cannot be met. | FastAPI · UI · LLM | [open ↗](https://film-render-budget-planner.demo.tanglement.ai) | [README](projects/film-render-budget-planner/README.md) |
| 203 | **fan-drop-launch-gate** | Pre-launch gate for an artist drop: Firestore-style rules tested for fan-data leaks, a model that proposes fixes which code applies and re-tests, a drop-day cache and queue plan graded by a simulator, and a go/no-go gate. | TypeScript · Node · UI · LLM | [open ↗](https://fan-drop-launch-gate.demo.tanglement.ai) | [README](projects/fan-drop-launch-gate/README.md) |
| 204 | **ai-tool-security-intake-desk** | Security review of an AI tool before anyone signs in: a model picks the binding sentence where a vendor's text competes with itself, code reads the values, flags contradictions and planted instructions, scores Google OAuth scopes and data handling, and an approved tool gets a Workspace change plan that needs a second person, with an audit chain and drift check. | FastAPI · UI · LLM | [open ↗](https://ai-tool-security-intake-desk.demo.tanglement.ai) | [README](projects/ai-tool-security-intake-desk/README.md) |
| 205 | **detection-library-assistant** | Sigma detection library: finds ATT&CK gaps from a threat report, drafts and backtests a rule, translates it to SPL, KQL and OpenSearch, and gates approval. | FastAPI · UI · LLM | [open ↗](https://detection-library-assistant.demo.tanglement.ai) | [README](projects/detection-library-assistant/README.md) |
| 206 | **wellness-plan-claims-desk** | Plan-benefit claims desk: a model maps messy vet invoice lines to benefits, code prices them in integer cents (limits, grace, discount), staff approve, idempotent ledger; eval gate counts wrong coverage in dollars | TypeScript · Node · LLM | [open ↗](https://wellness-plan-claims-desk.demo.tanglement.ai) | [README](projects/wellness-plan-claims-desk/README.md) |
| 207 | **point-of-injury-data-relay** | Vitals from the point of injury: signed store-and-forward through a link outage, tamper, loss and duplicate detection, FHIR export, validated LLM handoff. | FastAPI · UI · LLM | [open ↗](https://point-of-injury-data-relay.demo.tanglement.ai) | [README](projects/point-of-injury-data-relay/README.md) |
| 208 | **litigation-batch-review-pipeline** | Batch first-pass document review that survives crashes and bad model output: idempotent resume, cache, failover, quote-grounding checks, dead letters, and a guardrails on/off eval. | Python · FastAPI · UI · LLM | [open ↗](https://litigation-batch-review-pipeline.demo.tanglement.ai) | [README](projects/litigation-batch-review-pipeline/README.md) |
| 209 | **ar-cash-application-agent** | Applies incoming contractor payments to open invoices for a building-materials supplier. Code matches by invoice number, PO or amount, checks discount windows and decides what posts; the model only breaks ties between candidate invoices and drafts the customer note, with its figures checked. Eval gate with checks that can be switched off. React front end, SQL ledger. | React · FastAPI · LLM | [open ↗](https://ar-cash-application-agent.demo.tanglement.ai) | [README](projects/ar-cash-application-agent/README.md) |
| 210 | **hiring-leader-twin-qa-desk** | Acceptance desk for an AI version of a hiring leader: guarded and naive builds answer side by side, with grounded facts, refusals, AI disclosure, memory and a scored eval. | FastAPI · UI · LLM | [open ↗](https://hiring-leader-twin-qa-desk.demo.tanglement.ai) | [README](projects/hiring-leader-twin-qa-desk/README.md) |
| 211 | **[legacy-money-path-strangler](https://legacy-money-path-strangler.demo.tanglement.ai)** | Retires an old booking and checkout API slice by slice: replays recorded traffic through old and new, shows a payment retry double-charging, orders the migration by risk and dependency, and gates agent-written payment code with a Go parser. | Go · UI · LLM | [open ↗](https://legacy-money-path-strangler.demo.tanglement.ai) | [README](projects/legacy-money-path-strangler/README.md) |
| 212 | **operator-run-console** | Console for an AI operator working a card-dispute queue: live WebSocket run trace, personal data redacted before the model, cited policy retrieval, a human approval gate for large refunds, and a verifiable audit chain. | React · TypeScript · FastAPI · WebSocket · LLM | [open ↗](https://operator-run-console.demo.tanglement.ai) | [README](projects/operator-run-console/README.md) |
| 213 | **device-fleet-capacity-lab** | Device cloud capacity lab: load-tests a fleet of iOS simulators, Android emulators and Mac build runners against a partner-launch spike, models months-to-breach and host order dates, and grades a model-proposed plan in the simulator. | FastAPI · UI · LLM | [open ↗](https://device-fleet-capacity-lab.demo.tanglement.ai) | [README](projects/device-fleet-capacity-lab/README.md) |
| 214 | **legacy-cfml-strangler-planner** | Scans ColdFusion and SQL Server modules for card and health data, ports a slice to Node/TypeScript on Postgres with a processor token in place of the card columns, and schedules cutovers around Open Enrollment; model output is checked by code. | FastAPI · UI · LLM | [open ↗](https://legacy-cfml-strangler-planner.demo.tanglement.ai) | [README](projects/legacy-cfml-strangler-planner/README.md) |
| 215 | **grid-inspection-pilot-desk** | Utility inspection-AI pilot kit: scoping, validation on the customer's own sample, signed work orders, cited security answers. | FastAPI · UI · LLM | [open ↗](https://grid-inspection-pilot-desk.demo.tanglement.ai) | [README](projects/grid-inspection-pilot-desk/README.md) |
| 216 | **dispatch-ask-ship-loop** | Vague dispatcher message to scoped questions, a measured before/after on synthetic dispatch data, a weekly note with model numbers checked by code, and a rule-based review of an AI-written NATS consumer. | TypeScript, Node 20 | [open ↗](https://dispatch-ask-ship-loop.demo.tanglement.ai) | [README](projects/dispatch-ask-ship-loop/README.md) |
| 217 | **service-resolution-copilot** | Service tickets answered from resolved cases: hybrid retrieval scored against keyword and vector search, a cited reply whose citations and numbers code verifies, abstention when no case fits, escalation on safety wording, PII removed before the model, and an approval gate with a release-gate eval. | FastAPI · UI · LLM | [open ↗](https://service-resolution-copilot.demo.tanglement.ai) | [README](projects/service-resolution-copilot/README.md) |
| 218 | **payment-requirements-to-graphql-spec** | Legal-payments requirement text to checked trust-accounting rules, a generated GraphQL schema and end-to-end attack scenarios that expose what the requirement leaves open (Next.js/TypeScript). | Next.js · TypeScript · GraphQL · LLM | [open ↗](https://payment-requirements-to-graphql-spec.demo.tanglement.ai) | [README](projects/payment-requirements-to-graphql-spec/README.md) |
| 219 | **maintenance-manual-qa-engine** | Questions over synthetic maintenance manuals. Ingestion keeps each procedure and its warning whole and turns table rows into records; hybrid keyword and embedding search finds the passage; fault-code and torque lookups run as tools; answers cite manual, page and section and refuse when the manuals do not say; an optional model phrases the answer and code checks its citations and numbers. Eval compares chunking and retrieval setups with a regression gate. | Python · FastAPI · RAG | [open ↗](https://maintenance-manual-qa-engine.demo.tanglement.ai) | [README](projects/maintenance-manual-qa-engine/README.md) |
| 220 | **conversation-agent-runtime-lab** | A booking agent that talks to one customer over SMS, voice and web chat, with code checking every model proposal, a trace per turn, a seeded fleet simulation of latency and cost, and a release gate that blocks a cheaper but less accurate prompt. | FastAPI · UI · LLM | [open ↗](https://conversation-agent-runtime-lab.demo.tanglement.ai) | [README](projects/conversation-agent-runtime-lab/README.md) |
| 221 | **scoring-pipeline-diligence-desk** | Review of a crashing creator-ranking job: crash clusters, ranked risk register, hardened rerun checked against a clean feed, investor talking points with validated ids and numbers. | FastAPI · UI · LLM | [open ↗](https://scoring-pipeline-diligence-desk.demo.tanglement.ai) | [README](projects/scoring-pipeline-diligence-desk/README.md) |
| 222 | **rollout-slo-gate-review** | Incident desk for a GitOps-on-Kubernetes service in Go: multi-window burn-rate alerts, blame for the one change that fits onset, service and scope (decoys shown), a canary-versus-baseline rollout gate, human-approved simulated remediation, and a model-written blameless review whose citations and numbers are code-checked. | Go · UI · LLM | [open ↗](https://rollout-slo-gate-review.demo.tanglement.ai) | [README](projects/rollout-slo-gate-review/README.md) |
| 223 | **permit-plan-review-agents** | Permit plan review as a durable multi-agent workflow: parallel specialist agents, retries, replay and resume, an INCOMPLETE verdict when an agent dies, findings tied to plan elements, revision memory, model comments checked against computed numbers; [live](https://permit-plan-review-agents.demo.tanglement.ai) |
| 224 | **[citizen-automation-safety-gate](https://citizen-automation-safety-gate.demo.tanglement.ai)** | Safety gate for automations non-engineers get from an AI assistant: rules plus a simulated dry run decide ship, engineer review or block; model explanations and fixes are accepted only if code agrees. | FastAPI · UI · LLM | [open ↗](https://citizen-automation-safety-gate.demo.tanglement.ai) | [README](projects/citizen-automation-safety-gate/README.md) |
| 225 | **agent-native-issue-tracker** | Issue tracker with native AI: plain-language report becomes a structured issue (rules first, model for gaps, output validated), redaction before model calls, duplicate check, scoped agent teammate with approval, durable crash-and-resume runs, eval gate on urgent misses | TypeScript · GraphQL · LLM | [open ↗](https://agent-native-issue-tracker.demo.tanglement.ai) | [README](projects/agent-native-issue-tracker/README.md) |
| 226 | **channel-stock-drift-agent** | Stock-count drift finder: lost, duplicated and rate-limited updates across a webstore, two marketplaces and a ledger; code builds each repair behind a human gate, the model only explains; per-fault eval | TypeScript · Node · LLM | [open ↗](https://channel-stock-drift-agent.demo.tanglement.ai) | [README](projects/channel-stock-drift-agent/README.md) |
| 227 | **master-schedule-repair-desk** | School timetable repair desk: a rule checker finds what a closure or leave breaks, code ranks legal repairs by students left without a seat, the model picks and words the teacher notice, both checked; stops when no certified substitute exists | Python · FastAPI · LLM | [open ↗](https://master-schedule-repair-desk.demo.tanglement.ai) | [README](projects/master-schedule-repair-desk/README.md) |
| 228 | **payroll-change-agent-loop** | A change request for a payroll service goes through spec, plan, execute, verify: a model drafts the rule change, code applies it to a copy and checks scope, ranges, invariants and the ticket's examples, failures go back for another draft, a person approves. 15 hostile patches in the eval. | [live](https://payroll-change-agent-loop.demo.tanglement.ai) |
| 229 | **agent-human-work-allocator** | Allocates a sprint's work between engineers and coding agents under review-hour limits and data-class controls (PHI, NPI): blocks unsafe agent assignments, reports saving net of review and rework, model sorts requests and drafts a board note that code checks. | FastAPI · UI · LLM | [open ↗](https://agent-human-work-allocator.demo.tanglement.ai) | [README](projects/agent-human-work-allocator/README.md) |
| 230 | **agent-action-trace-auditor** | A coding agent's summary checked against its endpoint trace: claims verified or contradicted, scope, weakened tests, credential reads, injected instructions, stuck loops. Accept, redirect or take over; model-worded notes checked by code; 180-run eval against two simpler rules. | FastAPI · UI · LLM | [open ↗](https://agent-action-trace-auditor.demo.tanglement.ai) | [README](projects/agent-action-trace-auditor/README.md) |
| 231 | **recovery-negotiation-agent** | An agent that talks to someone behind on a bill. Code decides who may be contacted, how and when, and which payment plan to offer; the model only phrases it, and a guard checks every reply, with a review queue, an audit chain and an offline eval. | FastAPI · UI · LLM | [open ↗](https://recovery-negotiation-agent.demo.tanglement.ai) | [README](projects/recovery-negotiation-agent/README.md) |
| 232 | **video-pipeline-search-lab** | Eight videos run through a five-stage pipeline with spot-GPU reclaims, a corrupt upload and a lost acknowledgement, comparing per-stage checkpoints with whole-asset retry on cost and duplicates; then tenant-scoped hybrid retrieval with re-ranking, a labelled eval, and cited answers whose citations code verifies. | Go 1.22 | [open ↗](https://video-pipeline-search-lab.demo.tanglement.ai) | [README](projects/video-pipeline-search-lab/README.md) |
| 233 | **roadmap-capacity-negotiator** | Quarter planner for an engineering head: what fits after bug fixes, on-call and a reliability hold, which hard deadline slips, and a hire or no-hire verdict; a model sorts incoming requests and drafts replies that code checks. | FastAPI · UI · LLM | [open ↗](https://roadmap-capacity-negotiator.demo.tanglement.ai) | [README](projects/roadmap-capacity-negotiator/README.md) |
| 234 | **[usage-invoice-reconciliation-desk](https://usage-invoice-reconciliation-desk.demo.tanglement.ai)** | Recomputes each tenant's invoice from raw usage events and explains why the wrong ones are wrong (a second pass drops look-alikes), checks an autonomous agent's requests against plan entitlements, and computes who pays more in a pricing change; a model explains and proposes, code checks its words. | FastAPI · UI · LLM | [open ↗](https://usage-invoice-reconciliation-desk.demo.tanglement.ai) | [README](projects/usage-invoice-reconciliation-desk/README.md) |
| 235 | **[eng-org-handoff-readiness](https://eng-org-handoff-readiness.demo.tanglement.ai)** | Readiness board for handing over an engineering org that handles medical records: credential ownership, runbook exit tests, release gates (labelled LLM eval set, data reconciliation), interviewer calibration, and model drafts that code checks. | FastAPI · UI · LLM | [open ↗](https://eng-org-handoff-readiness.demo.tanglement.ai) | [README](projects/eng-org-handoff-readiness/README.md) |
| 236 | **[governed-analysis-mcp-server](https://governed-analysis-mcp-server.demo.tanglement.ai)** | MCP server that gives an AI agent governed access to data: scoped tokens, PII masked unless the token is cleared, read-only SQL enforced by the database, hash-chained audit with replay by result hash, an org switch that turns AI off, a router that answers exact questions without a model, and a model sentence rejected if it states a number the results lack; 13-question eval and 12-attack red team. |
| 237 | **monitoring-miss-replay-desk** | Replays a production incident on a gateway, Fargate, Aurora and Lambda stack against the alarms in place, finds the signals nobody alerted on, and grades a model-proposed alarm by replaying it against the incident and a quiet day, with Terraform out. | FastAPI · UI · LLM | [open ↗](https://monitoring-miss-replay-desk.demo.tanglement.ai) | [README](projects/monitoring-miss-replay-desk/README.md) |
| 238 | **[lead-qualification-agent-audit](https://lead-qualification-agent-audit.demo.tanglement.ai)** | An AI lead-qualification agent for a sale-leaseback business, replayed through the failures LLM agents hit in production (invented fields, injected instructions, PII echo, malformed output, wrong arithmetic, provider outage): a naive agent and a guarded one run side by side on the same model output, with a per-class eval and one declared gap. | FastAPI · UI · LLM | [open ↗](https://lead-qualification-agent-audit.demo.tanglement.ai) | [README](projects/lead-qualification-agent-audit/README.md) |
| 239 | **playback-incident-triage** | Video-playback incident triage: duplicate-safe event ingest, code finds the slice that explains slow first frames, rebuffering and decoder errors and the release that lines up, picks focused vs durable fix; a model drafts the customer note, labelled by tier; [live](https://playback-incident-triage.demo.tanglement.ai) |
| 240 | **street-condition-map** | Map explorer for street-condition detections from a vehicle survey: plain-English questions become a validated spatial query (model-proposed, code-checked) with the PostGIS equivalent shown, hex-binned tiles open into single detections across three survey passes, action requests are refused. | FastAPI · UI · LLM | [open ↗](https://street-condition-map.demo.tanglement.ai) | [README](projects/street-condition-map/README.md) |
| 241 | **sponsor-saas-soc2-readiness-desk** | SOC 2 readiness review of a multi-tenant sponsorship-analytics SaaS: live probes, ranked risk register with a 30/60/90 plan, and a security questionnaire answered only from the evidence. | FastAPI · UI · LLM | [open ↗](https://sponsor-saas-soc2-readiness-desk.demo.tanglement.ai) | [README](projects/sponsor-saas-soc2-readiness-desk/README.md) |
| 242 | **startup-infra-audit** | An infrastructure audit for a small multi-cloud repo: rules check Terraform, CI workflows, a Dockerfile and Kubernetes, each problem gets a patch that is re-scanned before it is accepted, and a model explains it in plain words. | Python · FastAPI · Terraform · GitHub Actions · Kubernetes · LLM | [open ↗](https://startup-infra-audit.demo.tanglement.ai) | [README](projects/startup-infra-audit/README.md) |
| 243 | **ai-usage-sensor-risk-pipeline** | Endpoint sensors report AI use: an event-driven pipeline builds each tenant's AI app inventory, scores risk and decides allow, coach or block by policy, with redaction and a scored eval. | FastAPI · UI · LLM | [open ↗](https://ai-usage-sensor-risk-pipeline.demo.tanglement.ai) | [README](projects/ai-usage-sensor-risk-pipeline/README.md) |
| 244 | **dataroom-claim-checker** | Messy deal data room with unknown layouts: schema-inferring ingestion with quarantined rows, deterministic source-traced metrics, management claims checked (confirmed / contradicted / needs review / no data), guarded SQL, agent trace with a subagent, per-class eval with a regression gate. | FastAPI · SQLite · UI | [open ↗](https://dataroom-claim-checker.demo.tanglement.ai) | [README](projects/dataroom-claim-checker/README.md) |
| 245 | **embedded-analytics-sdk** | Ask a question in plain English inside a host app and get a chart, a table, the SQL and a one-line summary, limited to one customer by a signed token. The model proposes a small JSON plan; code validates it, runs it read-only and cross-checks it. Widget, API and CLI, with an eval that counts cross-customer leaks. | FastAPI · UI · LLM | [open ↗](https://embedded-analytics-sdk.demo.tanglement.ai) | [README](projects/embedded-analytics-sdk/README.md) |
| 246 | **[provider-event-orchestrator](https://provider-event-orchestrator.demo.tanglement.ai)** | Plans a hire across payroll, benefits and bank providers, absorbs a scripted day of messy provider events, finds ledger mismatches, and has a model propose fixes that code checks before a person approves, with a hash-chained audit trail. | Java · UI · LLM | [open ↗](https://provider-event-orchestrator.demo.tanglement.ai) | [README](projects/provider-event-orchestrator/README.md) |
| 247 | **[repeat-incident-review-desk](https://repeat-incident-review-desk.demo.tanglement.ai)** | Replays an incident history to tell a repeat that is a process failure (earlier fix never verified) from a recurrence despite a verified fix and from a new failure mode, checks SOC 2 incident evidence and agent-change review, and has a model word the decision line that code rejects if it blames, invents a figure or skips the evidence. | FastAPI · UI · LLM | [open ↗](https://repeat-incident-review-desk.demo.tanglement.ai) | [README](projects/repeat-incident-review-desk/README.md) |
| 248 | **[sprinkler-hydraulic-design-checker](https://sprinkler-hydraulic-design-checker.demo.tanglement.ai)** | Sprinkler piping layout checker: a plain-English description becomes a plan-view layout, code runs the hydraulic calculation (pressure, flow, velocity, supply margin), a fix search resizes pipes, DXF round trip, and a model words the review with every number checked against the computed ones. | FastAPI · SVG UI · LLM | [open ↗](https://sprinkler-hydraulic-design-checker.demo.tanglement.ai) | [README](projects/sprinkler-hydraulic-design-checker/README.md) |
| 249 | **[claim-denial-agent-core](https://claim-denial-agent-core.demo.tanglement.ai)** | Denied insurance claims handled by a tool-based agent: three customers' one-off workflows generalized into one core with per-customer settings, an approval gate, idempotent submit, a guard on the model's appeal sentence, an audit chain and an offline eval. | FastAPI · UI · LLM | [open ↗](https://claim-denial-agent-core.demo.tanglement.ai) | [README](projects/claim-denial-agent-core/README.md) |
| 250 | **marketing-incrementality-readout** | Did the ads cause the sales? A geo-holdout test and a marketing-mix model on synthetic spend, intervals instead of points, and a model-written readout in which code rejects any number or direction that is not in the analysis. | [live](https://marketing-incrementality-readout.demo.tanglement.ai) | [README](projects/marketing-incrementality-readout/README.md) |
| 251 | **permission-aware-rag-connector** | RAG connector for a company's own data: model maps an unknown export, permissions filter before search, cited answers checked, audit chain, acceptance run, Helm/Terraform. | FastAPI · UI · LLM | [open ↗](https://permission-aware-rag-connector.demo.tanglement.ai) | [README](projects/permission-aware-rag-connector/README.md) |
| 252 | **intake-handoff-redaction-desk** | Intake notes to operations tickets: identifiers masked and clinical text withheld before the model, approval, retries, privacy eval, usage tracking | FastAPI · UI · LLM | [open ↗](https://intake-handoff-redaction-desk.demo.tanglement.ai) | [README](projects/intake-handoff-redaction-desk/README.md) |
| 253 | **selfserve-stateful-db-platform** | Ask for a database cluster in plain English; guardrails decide, GitOps files are generated, and the rollout stops itself if latency breaks the limit. | FastAPI · Terraform · Helm · Argo CD · LLM | [open ↗](https://selfserve-stateful-db-platform.demo.tanglement.ai) | [README](projects/selfserve-stateful-db-platform/README.md) |
| 254 | **campaign-data-health** | Is this number real? Data tests and cross-system checks decide whether a client report publishes; a model writes the note and code checks it. | Django · React · LLM | [open ↗](https://campaign-data-health.demo.tanglement.ai) | [README](projects/campaign-data-health/README.md) |
| 255 | **risk-agent-eval-gate** | A risk agent picks tools, code decides, and a change to the agent ships only if it passes the same labelled cases. | FastAPI · LangGraph · MCP · LLM | [open ↗](https://risk-agent-eval-gate.demo.tanglement.ai) | [README](projects/risk-agent-eval-gate/README.md) |
| 256 | **access-change-pr-gate** | Merge gate for IAM, Kubernetes RBAC and workload changes: rules block, model-proposed fixes are re-checked, admission webhook, approved just-in-time access. | Go · UI · LLM | [open ↗](https://access-change-pr-gate.demo.tanglement.ai) | [README](projects/access-change-pr-gate/README.md) |
| 257 | **phone-request-concierge** | A phoned-in request from an older adult becomes a booked service: rules and a grounded model read it, the dispatcher retries and fails over, emergencies go to a person. | TypeScript · GraphQL · REST · LLM | [open ↗](https://phone-request-concierge.demo.tanglement.ai) | [README](projects/phone-request-concierge/README.md) |
| 258 | **storage-vault-health-desk** | Storage-vault health: code computes spare shards, failure-domain alerts and a patch-reboot gate; a model drafts the incident brief and code checks its citations. | FastAPI · Prometheus · LLM | [open ↗](https://storage-vault-health-desk.demo.tanglement.ai) | [README](projects/storage-vault-health-desk/README.md) |
| 259 | **incident-command-desk** | An incident commander's desk: an agent gathers hashed evidence, a person approves every containment step, and the same record becomes the timeline, postmortem and board report. | FastAPI · UI · LLM | [open ↗](https://incident-command-desk.demo.tanglement.ai) | [README](projects/incident-command-desk/README.md) |
| 260 | **fund-tech-diligence-scorecard** | Technology diligence for a fund or portfolio company: findings quote the evidence, code scores, model readings wait for review, and a person approves the 100-day plan. | FastAPI · UI · LLM | [open ↗](https://fund-tech-diligence-scorecard.demo.tanglement.ai) | [README](projects/fund-tech-diligence-scorecard/README.md) |
| 261 | **collections-agent-golive-desk** | Taking a loan-collections agent live at a credit union: compliance rules are code, a model words the replies, and a golden-transcript gate blocks risky changes. | TypeScript · NestJS · Temporal · MCP · LLM | [open ↗](https://collections-agent-golive-desk.demo.tanglement.ai) | [README](projects/collections-agent-golive-desk/README.md) |
| 262 | **iac-attack-path-backlog** | Can someone on the internet reach the health data? Terraform is read as attack paths, fixes are ranked by paths closed, and a model only explains and sorts. | FastAPI · Terraform · UI · LLM | [open ↗](https://iac-attack-path-backlog.demo.tanglement.ai) | [README](projects/iac-attack-path-backlog/README.md) |
| 263 | **delegated-agent-delivery-harness** | An agent takes a ticket to production with only its developer's permissions: code gates every tool call, risky steps wait for a person, and the audit log is hash-chained. | Python · FastAPI · LLM | [open ↗](https://delegated-agent-delivery-harness.demo.tanglement.ai) | [README](projects/delegated-agent-delivery-harness/README.md) |
| 264 | **agent-least-privilege-analyzer** | AI agent cloud roles shrunk to what they actually use: reviewable IAM diffs, replay proof, cross-tenant alerts and drift; code gates the model's suggestions. | FastAPI · UI · LLM | [open ↗](https://agent-least-privilege-analyzer.demo.tanglement.ai) | [README](projects/agent-least-privilege-analyzer/README.md) |
| 265 | **fhir-feed-onboarding-gate** | Taking a new health plan's feed live: a model proposes FHIR fields, code checks them against the values, a person approves, and tenant-isolation attacks gate the release. | FastAPI · FHIR · LLM | [open ↗](https://fhir-feed-onboarding-gate.demo.tanglement.ai) | [README](projects/fhir-feed-onboarding-gate/README.md) |
| 266 | **signed-image-release-desk** | Is this image safe to ship? Reproducible multi-arch build, signed provenance checked at delivery, retention that spares what customers run, model triage of build failures. | FastAPI · OCI · UI · LLM | [open ↗](https://signed-image-release-desk.demo.tanglement.ai) | [README](projects/signed-image-release-desk/README.md) |
| 267 | **llm-gateway-surge-lab** | A 10x agent surge plus a vendor outage on one LLM gateway: a model proposes the routing fix, a simulator and guard rules judge it, a person approves. | FastAPI · UI · LLM | [open ↗](https://llm-gateway-surge-lab.demo.tanglement.ai) | [README](projects/llm-gateway-surge-lab/README.md) |
| 268 | **regulated-release-gate** | Infrastructure changes to patient-data systems promoted under change control: code decides, a model narrates, a non-author approves, and a failed soak rolls back. | FastAPI · Terraform · LLM | [open ↗](https://regulated-release-gate.demo.tanglement.ai) | [README](projects/regulated-release-gate/README.md) |
| 269 | **interconnect-terms-rag** | Which term governs across amended, scanned and unsigned solar deal PDFs: a model proposes a cited answer, code releases or blocks it, and a per-class eval gates every change. | FastAPI · OCR · UI · LLM | [open ↗](https://interconnect-terms-rag.demo.tanglement.ai) | [README](projects/interconnect-terms-rag/README.md) |
| 270 | **cobol-modernization-agent** | A COBOL business rule rewritten in Python: code extracts the rules, runs old and new side by side on boundary cases, and a person approves; a model explains and drafts. | FastAPI · LangGraph · MCP · UI · LLM | [open ↗](https://cobol-modernization-agent.demo.tanglement.ai) | [README](projects/cobol-modernization-agent/README.md) |
| 271 | **payments-error-budget-desk** | Card-payment SLOs paging on burn rate: code picks the verdict and gates every action, a model investigates and must cite its evidence, a person approves. | FastAPI · SLO · UI · LLM | [open ↗](https://payments-error-budget-desk.demo.tanglement.ai) | [README](projects/payments-error-budget-desk/README.md) |
| 272 | **attack-path-model-platform** | Scores network attack paths only when the model and the data hold up: release gates, canary rollback, quarantined batches; a model classifies assets and explains drift. | Python · FastAPI · LLM | [open ↗](https://attack-path-model-platform.demo.tanglement.ai) | [README](projects/attack-path-model-platform/README.md) |
| 273 | **commission-sync-agent** | Closed-deal webhooks posted to a ledger: when one fails a model proposes one tool call, code gates it, a person approves, and a new connector must match the ledger to the cent. | FastAPI · Terraform · UI · LLM | [open ↗](https://commission-sync-agent.demo.tanglement.ai) | [README](projects/commission-sync-agent/README.md) |
| 274 | **it-investment-assistant** | Config exports become a dependency graph you can question: code computes impact and invest/replace/retire advice with the rules that fired, a model only words the answer. | FastAPI · fastembed · DuckDB · LLM | [open ↗](https://it-investment-assistant.demo.tanglement.ai) | [README](projects/it-investment-assistant/README.md) |
| 275 | **claim-model-pipeline** | Gated release of a claim-note extraction model: IAM scan, per-field eval, canary with rollback, two-person approval, read-only agent tools. | FastAPI · Terraform · UI · LLM | [open ↗](https://claim-model-pipeline.demo.tanglement.ai) | [README](projects/claim-model-pipeline/README.md) |
| 276 | **platform-change-adoption-desk** | One platform change across 16 clusters: code plans waves and halts on errors, a model reads team replies and drafts notes, a person approves. | FastAPI · Terraform · Grafana · UI · LLM | [open ↗](https://platform-change-adoption-desk.demo.tanglement.ai) | [README](projects/platform-change-adoption-desk/README.md) |
| 277 | **sealed-code-vuln-hunter** | Finds exploitable bugs in a sample service and proves each by running it: signed findings with fixes, sealed source, hash-chained audit; a model writes exploit inputs. | Go · UI · LLM | [open ↗](https://sealed-code-vuln-hunter.demo.tanglement.ai) | [README](projects/sealed-code-vuln-hunter/README.md) |
| 278 | **detection-coverage-roadmap** | A detection program console: coverage counts only when a replayed attack raises an alert; a model drafts rules, a quality gate and a named human decide. | FastAPI · SQLite · UI · LLM | [open ↗](https://detection-coverage-roadmap.demo.tanglement.ai) | [README](projects/detection-coverage-roadmap/README.md) |
| 279 | **paved-path-drift-desk** | Finds risky access and secrets in Terraform, Kubernetes and CI files, including changes made outside code: a model proposes the fix, the scanner accepts or rejects it, and paved paths are ranked by risk removed. | FastAPI · Terraform · UI · LLM | [open ↗](https://paved-path-drift-desk.demo.tanglement.ai) | [README](projects/paved-path-drift-desk/README.md) |
| 280 | **exposure-decision-desk** | Which findings to fix now, which can wait, and how to defend that: exploit proof, attack paths, checked AI justifications, two-person risk acceptance. | FastAPI · UI · LLM | [open ↗](https://exposure-decision-desk.demo.tanglement.ai) | [README](projects/exposure-decision-desk/README.md) |
| 281 | **contract-variance-agent** | Money lost between contracts and payments, proved from the clause text: code computes every dollar, a model reads awkward clauses and drafts the memo, design changes are scored in dollars. | FastAPI · UI · LLM | [open ↗](https://contract-variance-agent.demo.tanglement.ai) | [README](projects/contract-variance-agent/README.md) |
| 282 | **carry-waterfall-engine** | Carried interest per team member, explained: AI-read plan terms with quotes, two-person approval, exact-cents waterfall, audit log. | FastAPI · UI · LLM | [open ↗](https://carry-waterfall-engine.demo.tanglement.ai) | [README](projects/carry-waterfall-engine/README.md) |
| 283 | **soc2-evidence-collector** | Provider settings become a SOC 2 pass/fail control matrix with a hashed evidence pack, and legal data requests are held until verified: code decides, a model reads and drafts, and code checks what it says. | FastAPI · SOC 2 · UI · LLM | [open ↗](https://soc2-evidence-collector.demo.tanglement.ai) | [README](projects/soc2-evidence-collector/README.md) |
| 284 | **hosted-agent-control-plane** | Hosted AI agents for several customers: a model plans each step, code gates it, isolates tenants, recovers lost nodes and rolls back bad releases. | TypeScript · Node · UI · LLM | [open ↗](https://hosted-agent-control-plane.demo.tanglement.ai) | [README](projects/hosted-agent-control-plane/README.md) |
| 285 | **graphql-kafka-load-review** | Design review for a loan-offer GraphQL gateway on Kafka: load-test it, let a model propose a change, and let the same load test and change-control gates decide. | Go · GraphQL · Kafka (simulated) · LLM | [open ↗](https://graphql-kafka-load-review.demo.tanglement.ai) | [README](projects/graphql-kafka-load-review/README.md) |
| 286 | **mysql-rds-cutover-rehearsal** | Rehearses an on-prem MySQL to RDS cutover on two real database servers under live writes: GO only if the switch and the way back lose nothing; a model reads the worry and the log. | FastAPI · MariaDB · Ansible · LLM | [open ↗](https://mysql-rds-cutover-rehearsal.demo.tanglement.ai) | [README](projects/mysql-rds-cutover-rehearsal/README.md) |
| 287 | **team-scorecard-desk** | One team's week: service Scorecards, a gate for AI-written changes where a model can only add caution, and a quarter plan after on-call load, with the pushback note checked by code. | FastAPI · UI · LLM | [open ↗](https://team-scorecard-desk.demo.tanglement.ai) | [README](projects/team-scorecard-desk/README.md) |
| 288 | **ai-analyst-pilot-desk** | One AI-analyst pilot from discovery notes to technical yes: requirements quoting the customer, a semantic-layer analyst that declines what it cannot answer, and a gate held by code. | FastAPI · SQLite · semantic layer · LLM | [open ↗](https://ai-analyst-pilot-desk.demo.tanglement.ai) | [README](projects/ai-analyst-pilot-desk/README.md) |
| 289 | **metered-llm-queue-slice** | A family learning app's AI request path: filtered, queued, answered by a model, checked and priced, with a dead-letter queue, an eval gate and AWS Terraform (validated, not applied). | FastAPI · Terraform · UI · LLM | [open ↗](https://metered-llm-queue-slice.demo.tanglement.ai) | [README](projects/metered-llm-queue-slice/README.md) |
| 290 | **prometheus-burn-pager** | Who gets paged: a real Prometheus evaluates burn-rate rules, a model's root cause is checked against the evidence, and code refuses the wrong fix. | FastAPI · Prometheus · LLM | [open ↗](https://prometheus-burn-pager.demo.tanglement.ai) | [README](projects/prometheus-burn-pager/README.md) |
| 291 | **realtime-risk-decisioning** | Payments decided by tested rules in code; AI writes a checked analyst note and drafts rules that must pass a backtest and a human approval. | FastAPI · UI · LLM | [open ↗](https://realtime-risk-decisioning.demo.tanglement.ai) | [README](projects/realtime-risk-decisioning/README.md) |
| 292 | **turnover-desk** | A rental guest's message becomes a dispatched work order: a model reads it, tested code decides urgency, who goes and what needs approval; outage drill and evals. | TypeScript · React · AWS CDK · LLM | [open ↗](https://turnover-desk.demo.tanglement.ai) | [README](projects/turnover-desk/README.md) |
| 293 | **agent-pr-verification-gate** | Agent-written pull requests: code selects the tests and blocks unsafe changes, a model proposes checks that must quote the line, a person approves risky ones. | FastAPI · CI · UI · LLM | [open ↗](https://agent-pr-verification-gate.demo.tanglement.ai) | [README](projects/agent-pr-verification-gate/README.md) |
| 294 | **fund-ai-readiness-triage** | An investment firm's first AI week: readiness score, request triage where the model can only tighten the reading, vendor terms checked sentence by sentence, and a 90-day plan. | FastAPI · UI · LLM | [open ↗](https://fund-ai-readiness-triage.demo.tanglement.ai) | [README](projects/fund-ai-readiness-triage/README.md) |
| 295 | **classroom-ai-cost-router** | LLM spend per classroom AI tool: code redacts student data and blocks jailbreaks, routes by a quality floor, and a person approves budget fixes; districts isolated by Postgres row security. | Next.js · TypeScript · PGlite · LLM | [open ↗](https://classroom-ai-cost-router.demo.tanglement.ai) | [README](projects/classroom-ai-cost-router/README.md) |
| 296 | **judge-calibration-bench** | Can an LLM judge be trusted to score an agent: a code grader, two judge prompts calibrated on labelled runs, and a gate that blocks the weak judge. | FastAPI · UI · LLM | [open ↗](https://judge-calibration-bench.demo.tanglement.ai) | [README](projects/judge-calibration-bench/README.md) |
| 297 | **broker-submission-desk** | Insurance submissions: code accepts only fields it can quote from the document, a person settles conflicts, quotes are compared on coverage, and carrier appetite is searched. | FastAPI · UI · LLM | [open ↗](https://broker-submission-desk.demo.tanglement.ai) | [README](projects/broker-submission-desk/README.md) |
| 298 | **agent-taint-firewall** | A firewall for an AI security agent's tool calls: code checks identity, grants, secrets and egress on every call, so a poisoned document cannot make it act. | FastAPI · UI · LLM | [open ↗](https://agent-taint-firewall.demo.tanglement.ai) | [README](projects/agent-taint-firewall/README.md) |
| 299 | **codepipeline-change-gate** | Writes the CloudFormation for a Bitbucket to CodeDeploy blue/green release with a ServiceNow change in the middle, then runs it through failure cases; code decides, a model only reads and summarizes. | Java 21 · Spring Boot · CloudFormation · LLM | [open ↗](https://codepipeline-change-gate.demo.tanglement.ai) | [README](projects/codepipeline-change-gate/README.md) |
| 300 | **gpu-queue-ops-desk** | A GPU cluster desk: plain-words job requests become Kubernetes and Slurm files, three schedulers are compared, node repairs need approval, and the roadmap is simulated. | FastAPI · Python · UI · LLM | [open ↗](https://gpu-queue-ops-desk.demo.tanglement.ai) | [README](projects/gpu-queue-ops-desk/README.md) |
| 301 | **agent-onsite-rollout-desk** | Install an AI agent into a customer environment, break its sign-in, network or integrations, then diagnose from the trace, fix and rerun; a model proposes each step and code decides. | FastAPI · UI · LLM | [open ↗](https://agent-onsite-rollout-desk.demo.tanglement.ai) | [README](projects/agent-onsite-rollout-desk/README.md) |
| 302 | **trading-signer-rotation-desk** | The key and delivery baseline for a trading API: rules gate infrastructure changes and withdrawal signing, keys and secrets rotate without dropping traffic, and a model triages key-use incidents. | Python · FastAPI · Terraform · Kubernetes · LLM | [open ↗](https://trading-signer-rotation-desk.demo.tanglement.ai) | [README](projects/trading-signer-rotation-desk/README.md) |
| 303 | **hybrid-failover-drill-agent** | Drill an on-prem to AWS failover: a model proposes the runbook steps, tested code gates each one, a person approves, and the Terraform, Ansible and CI code is included. | FastAPI · Terraform · Ansible · UI · LLM | [open ↗](https://hybrid-failover-drill-agent.demo.tanglement.ai) | [README](projects/hybrid-failover-drill-agent/README.md) |
| 304 | **oncall-first-responder-agent** | A page fires: the agent picks read-only checks, proves a root cause or says it cannot, and rolls back only if the team has earned that. | Python · FastAPI · UI · LLM | [open ↗](https://oncall-first-responder-agent.demo.tanglement.ai) | [README](projects/oncall-first-responder-agent/README.md) |
| 305 | **thesis-basket-runner** | Type a belief: a model proposes a basket, code enforces the limits, you approve, and paper orders survive timeouts and crashes without duplicates. | TypeScript · Node · MCP · LLM | [open ↗](https://thesis-basket-runner.demo.tanglement.ai) | [README](projects/thesis-basket-runner/README.md) |
| 306 | **agent-capability-harness** | Six reusable Pydantic AI capabilities for long-running agents: watch a bare agent fail and the same loop finish, with traces and an ablation gate. | Python · Pydantic AI · OpenTelemetry · UI · LLM | [open ↗](https://agent-capability-harness.demo.tanglement.ai) | [README](projects/agent-capability-harness/README.md) |
| 307 | **batch-control-plane-scale-planner** | Which part of a job control plane breaks first at 10x, which fix is safe, and whether a small team can land it in time. | Python · FastAPI · Terraform · UI · LLM | [open ↗](https://batch-control-plane-scale-planner.demo.tanglement.ai) | [README](projects/batch-control-plane-scale-planner/README.md) |
| 308 | **event-step-worker** | Event-triggered multi-step AI agent jobs in Go that survive a real worker kill: journaled steps, retries, one email, fair multi-tenant scheduling. | Go · UI · LLM | [open ↗](https://event-step-worker.demo.tanglement.ai) | [README](projects/event-step-worker/README.md) |
| 309 | **ai-spend-key-desk** | One owner for model API keys, spend, vendors and offboarding: a model reads the request, policy code decides. | FastAPI · UI · LLM | [open ↗](https://ai-spend-key-desk.demo.tanglement.ai) | [README](projects/ai-spend-key-desk/README.md) |
| 310 | **onprem-to-gcp-migration-planner** | Plan a data-center to Google Cloud move: code places each server and gates each cutover, a model reads owner notes for blockers, Terraform and runbook included. | Python · FastAPI · Terraform · UI · LLM | [open ↗](https://onprem-to-gcp-migration-planner.demo.tanglement.ai) | [README](projects/onprem-to-gcp-migration-planner/README.md) |
| 311 | **multi-brand-landing-zone** | Describe a new storefront brand in plain words and get gated Terraform, Argo CD and burn-rate alert files; a model reads the request and code decides. | FastAPI · Terraform · UI · LLM | [open ↗](https://multi-brand-landing-zone.demo.tanglement.ai) | [README](projects/multi-brand-landing-zone/README.md) |
| 312 | **worker-autoscaler-goodput-desk** | Multi-tenant worker autoscaling and goodput: a model proposes a policy, code gates and re-simulates it, a person approves. | Python · FastAPI · UI · LLM | [open ↗](https://worker-autoscaler-goodput-desk.demo.tanglement.ai) | [README](projects/worker-autoscaler-goodput-desk/README.md) |
| 313 | **region-failover-budget-drill** | Multi-region failover drills for an identity service: a model proposes the plan, code gates it, a person approves, and each tenant's error budget is reported. | FastAPI · UI · LLM | [open ↗](https://region-failover-budget-drill.demo.tanglement.ai) | [README](projects/region-failover-budget-drill/README.md) |
| 314 | **member-care-action-desk** | An agent finds a health-plan member's care gaps and proposes the next action: code decides what is true and allowed, a model drafts the message, a person approves. | Python · FastAPI · UI · LLM | [open ↗](https://member-care-action-desk.demo.tanglement.ai) | [README](projects/member-care-action-desk/README.md) |
| 315 | **contract-clause-negotiator** | Finds risky contract clauses, says why, drafts counter-wording, and sends nothing until a person approves it. | TypeScript · Express · GraphQL · React · LLM | [open ↗](https://contract-clause-negotiator.demo.tanglement.ai) | [README](projects/contract-clause-negotiator/README.md) |
| 316 | **game-ccu-forecast-planner** | Forecasts game players and scales the server fleet ahead of a rush: a model reads the event notice, code checks it, a person approves. | FastAPI · Python · UI · LLM | [open ↗](https://game-ccu-forecast-planner.demo.tanglement.ai) | [README](projects/game-ccu-forecast-planner/README.md) |
| 317 | **windows-fleet-rehydrate-desk** | Windows on EC2 from a plain-words request: CloudFormation from a golden image, guardrail checks, canary-gated rebuilds and post-move troubleshooting. | Python · FastAPI · UI · LLM | [open ↗](https://windows-fleet-rehydrate-desk.demo.tanglement.ai) | [README](projects/windows-fleet-rehydrate-desk/README.md) |
| 318 | **telemetry-cardinality-budget-desk** | Telemetry series budgets per namespace: a model proposes pipeline rules, code measures the saving and blocks any that would blind an alert or customer chart, and a person approves. | Python · FastAPI · OpenTelemetry · Prometheus · LLM | [open ↗](https://telemetry-cardinality-budget-desk.demo.tanglement.ai) | [README](projects/telemetry-cardinality-budget-desk/README.md) |
| 319 | **release-readiness-rollback-desk** | Should this agent release ship: named owners' readiness evidence, an error-budget burn gate with GitOps rollback, and a model review of the rollback plan. | [live](https://release-readiness-rollback-desk.demo.tanglement.ai) | [README](projects/release-readiness-rollback-desk/README.md) |
| 320 | **partner-launch-control** | One partner launch end to end: signed sandbox API, webhook service levels, a schema change gate, approval-gated agent tools over MCP and an evidence-based go/no-go. | Python · FastAPI · MCP · UI · LLM | [open ↗](https://partner-launch-control.demo.tanglement.ai) | [README](projects/partner-launch-control/README.md) |
| 321 | **rails-kube-cutover-desk** | Moving a payments-style Rails monolith from EC2 to Kubernetes: code hazards by line, rule-built manifests checked against a model review, a batch-cutoff release gate and an SLI rollback. | Rails · Hotwire · LLM | [open ↗](https://rails-kube-cutover-desk.demo.tanglement.ai) | [README](projects/rails-kube-cutover-desk/README.md) |
| 322 | **security-ownership-router** | Security findings read first by a model, routed to owning teams by code, with a posture report and a hash-chained decision log. | Python · FastAPI · UI · LLM | [open ↗](https://security-ownership-router.demo.tanglement.ai) | [README](projects/security-ownership-router/README.md) |
| 323 | **test-first-fix-agent** | A coding agent must show a bug with a failing test before its fix is considered; code checks the fix and money paths need two approvers. | FastAPI · LangGraph · UI · LLM | [open ↗](https://test-first-fix-agent.demo.tanglement.ai) | [README](projects/test-first-fix-agent/README.md) |
| 324 | **multicloud-release-drift-gate** | One release across four environments: Terraform plan drift, error budget and restore-drill age decide promote or hold, and a model picks the hand-edit behind the logs. | Python · FastAPI · Terraform · UI · LLM | [open ↗](https://multicloud-release-drift-gate.demo.tanglement.ai) | [README](projects/multicloud-release-drift-gate/README.md) |
| 325 | **infra-operating-review-desk** | Infrastructure operating review: a model reads incident writeups, code builds a funded roadmap with owners and blocks approval while a critical risk is unanswered. | Python · FastAPI · UI · LLM | [open ↗](https://infra-operating-review-desk.demo.tanglement.ai) | [README](projects/infra-operating-review-desk/README.md) |
| 326 | **pipeline-hardening-agent** | An agent hardens CI workflows and Dockerfiles: a model writes the judgement edits and code refuses any that change what the pipeline does. | Go · UI · LLM | [open ↗](https://pipeline-hardening-agent.demo.tanglement.ai) | [README](projects/pipeline-hardening-agent/README.md) |
| 327 | **model-access-policy-gate** | A team's model-access request is checked for data class, provider terms, fallback, budget and quota: a model proposes the compliant route, code verifies it, a person approves. | FastAPI · UI · LLM | [open ↗](https://model-access-policy-gate.demo.tanglement.ai) | [README](projects/model-access-policy-gate/README.md) |
| 328 | **plugin-pr-security-reviewer** | A plugin pull request is scanned for five defect classes: a model picks one fix per finding, code applies it, re-scans and refuses silencing or collateral edits. | FastAPI · UI · LLM | [open ↗](https://plugin-pr-security-reviewer.demo.tanglement.ai) | [README](projects/plugin-pr-security-reviewer/README.md) |
| 329 | **platform-rationalization-desk** | An enterprise platform portfolio held to 99.9% availability and a 15% change-failure target: AI-change approver policy per platform and a retirement plan whose savings, migration cost and blockers are computed by code, with the executive note checked. | FastAPI · UI · LLM | [open ↗](https://platform-rationalization-desk.demo.tanglement.ai) | [README](projects/platform-rationalization-desk/README.md) |
| 330 | **team-slo-rollout-planner** | One reliability standard rolled out to teams that run differently: the stack's real availability ceiling, matching burn-rate alerts and a rollout wave, proposed by a model and checked in code. | FastAPI · UI · LLM | [open ↗](https://team-slo-rollout-planner.demo.tanglement.ai) | [README](projects/team-slo-rollout-planner/README.md) |
| 331 | **ml-pipeline-change-validator** | A clinical-risk model pipeline with hashed, cached steps that resume after a killed worker, and a gate that rejects a library, data or config change if model quality or the patient mix shifts, with the review note checked by code. | FastAPI · UI · LLM | [open ↗](https://ml-pipeline-change-validator.demo.tanglement.ai) | [README](projects/ml-pipeline-change-validator/README.md) |
| 332 | **mailroom-triage-router** | Scanned business mail is classified and routed: a model proposes, code checks the class, check amount and payee against the scan and the workflow rules, a person approves. | FastAPI · UI · LLM | [open ↗](https://mailroom-triage-router.demo.tanglement.ai) | [README](projects/mailroom-triage-router/README.md) |
| 333 | **benefit-payout-run-desk** | A government-benefit payout run: idempotent submission with bounded retries, a double-entry ledger, holds before money moves, and bank-file reconciliation, with the operations note checked by code. | FastAPI · UI · LLM | [open ↗](https://benefit-payout-run-desk.demo.tanglement.ai) | [README](projects/benefit-payout-run-desk/README.md) |
| 334 | **multi-team-delivery-rebalancer** | Three teams, one quarter: capacity, a cross-team dependency and the QA window checked in code, a model proposes the rebalance and a director approves. | FastAPI · UI · LLM | [open ↗](https://multi-team-delivery-rebalancer.demo.tanglement.ai) | [README](projects/multi-team-delivery-rebalancer/README.md) |
| 335 | **llm-agent-risk-mapper** | A security review desk for AI agents: tools, permissions and credentials, or a prompt or reply, are mapped to the OWASP LLM Top 10 and MITRE ATLAS and the fixes sorted into fix before launch, monitor and accept, with a model-written summary checked by code. | FastAPI · UI · LLM | [open ↗](https://llm-agent-risk-mapper.demo.tanglement.ai) | [README](projects/llm-agent-risk-mapper/README.md) |
| 336 | **byoc-install-preflight** | A preflight for installing into a customer's own AWS account: SCPs, egress proxy, private networking, version skew and standing access are checked before anything is installed, with narrow requests drafted for the customer and an approval gate. | FastAPI · UI · LLM | [open ↗](https://byoc-install-preflight.demo.tanglement.ai) | [README](projects/byoc-install-preflight/README.md) |
| 337 | **multi-model-reliability-desk** | A reliability review for a multi-model AI backend: error-budget burn, a failover chain checked against the request deadline, and per-organization usage limits, with a model-written status note checked by code. | FastAPI · UI · LLM | [open ↗](https://multi-model-reliability-desk.demo.tanglement.ai) | [README](projects/multi-model-reliability-desk/README.md) |
| 338 | **knowledge-graph-access-guard** | An agent answers from a labelled knowledge graph: a model proposes which facts to cite, code verifies every citation against the asker's role, freshness and retrieval before release. | FastAPI · UI · LLM | [open ↗](https://knowledge-graph-access-guard.demo.tanglement.ai) | [README](projects/knowledge-graph-access-guard/README.md) |
| 339 | **agent-reply-failure-explainer** | A developer building on an email API for agents writes in: "my agent didn't respond to this email." This page takes the message's delivery timeline (receive, authentication, policy, webhook, send) and returns the one stage that stopped it, the exact events that prove it, the fix, and the sentence support would send. | FastAPI · UI · LLM | [open ↗](https://agent-reply-failure-explainer.demo.tanglement.ai) | [README](projects/agent-reply-failure-explainer/README.md) |
| 340 | **agent-runtime-isolation-reviewer** | A reviewer for the compute layer of a platform that hosts and deploys AI agents. | FastAPI · UI · LLM | [open ↗](https://agent-runtime-isolation-reviewer.demo.tanglement.ai) | [README](projects/agent-runtime-isolation-reviewer/README.md) |
| 341 | **agent-work-safeguards-desk** | People direct AI agents; the platform decides whether agent work may reach customers. | FastAPI · UI · LLM | [open ↗](https://agent-work-safeguards-desk.demo.tanglement.ai) | [README](projects/agent-work-safeguards-desk/README.md) |
| 342 | **agent-workflow-compliance-gate** | A compliance gate for AI agents and automation workflows in a consumer fintech. | FastAPI · UI · LLM | [open ↗](https://agent-workflow-compliance-gate.demo.tanglement.ai) | [README](projects/agent-workflow-compliance-gate/README.md) |
| 343 | **agent-workflow-pii-audit-gate** | An AI agent that touches customer records is only shippable if it keeps PII where policy says and leaves an audit trail. | FastAPI · UI · LLM | [open ↗](https://agent-workflow-pii-audit-gate.demo.tanglement.ai) | [README](projects/agent-workflow-pii-audit-gate/README.md) |
| 344 | **ai-adoption-roi-scorecard** | A scorecard for a lean engineering team that is adopting coding agents and wants the gains measured instead of assumed. | FastAPI · UI · LLM | [open ↗](https://ai-adoption-roi-scorecard.demo.tanglement.ai) | [README](projects/ai-adoption-roi-scorecard/README.md) |
| 345 | **ai-assisted-code-change-bar** | Checks a code change written with AI assistance against a platform team's quality and safety bar before it merges, and explains the verdict with verified citations. | FastAPI · UI · LLM | [open ↗](https://ai-assisted-code-change-bar.demo.tanglement.ai) | [README](projects/ai-assisted-code-change-bar/README.md) |
| 346 | **ai-delivery-governance-board** | An engineering executive has to decide how fast each program may adopt AI-assisted coding without losing control of quality, security or budget. | FastAPI · UI · LLM | [open ↗](https://ai-delivery-governance-board.demo.tanglement.ai) | [README](projects/ai-delivery-governance-board/README.md) |
| 347 | **ai-practice-delivery-gate** | A release gate for an applied-AI consulting practice that builds dashboards, automations and AI agents inside its clients' cloud environments. | FastAPI · UI · LLM | [open ↗](https://ai-practice-delivery-gate.demo.tanglement.ai) | [README](projects/ai-practice-delivery-gate/README.md) |
| 348 | **ai-tooling-roi-review** | Leading an engineering org through AI adoption means measuring where coding agents earn their keep and retiring the rest. | FastAPI · UI · LLM | [open ↗](https://ai-tooling-roi-review.demo.tanglement.ai) | [README](projects/ai-tooling-roi-review/README.md) |
| 349 | **ai-workload-readiness-assessor** | Getting AI to run in production on AWS is mostly platform work: GPU pods that land on the right nodes, autoscaling on a signal that means something for a model server, metrics for inference latency and token throughput, Bedrock access scoped to the models actually used, an encrypted vector store, safe rollouts, a cap on spend per request, and a human in the loop for any agent that touches production. | FastAPI · UI · LLM | [open ↗](https://ai-workload-readiness-assessor.demo.tanglement.ai) | [README](projects/ai-workload-readiness-assessor/README.md) |
| 350 | **api-usage-credit-reconciler** | A metered API turns requests into credits, and customers dispute the bill. | FastAPI · UI · LLM | [open ↗](https://api-usage-credit-reconciler.demo.tanglement.ai) | [README](projects/api-usage-credit-reconciler/README.md) |
| 351 | **architecture-change-board-gate** | A principal architect holds sign-off on high-level designs and can block a release that breaks the standards. | FastAPI · UI · LLM | [open ↗](https://architecture-change-board-gate.demo.tanglement.ai) | [README](projects/architecture-change-board-gate/README.md) |
| 352 | **architecture-review-board-gate** | A gate for architecture decisions on a program that is built with AI coding agents. | FastAPI · UI · LLM | [open ↗](https://architecture-review-board-gate.demo.tanglement.ai) | [README](projects/architecture-review-board-gate/README.md) |
| 353 | **bridge-trust-assumption-checker** | A cross-chain bridge is only as safe as the assumptions behind it: who can sign, how long it waits for finality, whether a message can be replayed, how fast value can leave, and how long users have to exit before an upgrade. | FastAPI · UI · LLM | [open ↗](https://bridge-trust-assumption-checker.demo.tanglement.ai) | [README](projects/bridge-trust-assumption-checker/README.md) |
| 354 | **browser-agent-change-review-gate** | A coding agent wrote a change to a small browser-side signal-collection agent (device signals for bot and fraud detection). | FastAPI · UI · LLM | [open ↗](https://browser-agent-change-review-gate.demo.tanglement.ai) | [README](projects/browser-agent-change-review-gate/README.md) |
| 355 | **business-still-open-verifier** | An AI assistant that tells you a restaurant is open when it closed in the spring is the failure that a places API exists to prevent. | FastAPI · UI · LLM | [open ↗](https://business-still-open-verifier.demo.tanglement.ai) | [README](projects/business-still-open-verifier/README.md) |
| 356 | **campaign-send-plan-gate** | An AI agent can draft a campaign in a minute; what makes email reach inboxes is how much goes out, when, and from which domain. | FastAPI · UI · LLM | [open ↗](https://campaign-send-plan-gate.demo.tanglement.ai) | [README](projects/campaign-send-plan-gate/README.md) |
| 357 | **claim-denial-appeal-gate** | An insurer denied part of a patient's medical bill and an agent drafts the appeal. | FastAPI · UI · LLM | [open ↗](https://claim-denial-appeal-gate.demo.tanglement.ai) | [README](projects/claim-denial-appeal-gate/README.md) |
| 358 | **claims-agent-autonomy-gate** | A claims agent is only useful in production if it is clear what it may do alone. | FastAPI · UI · LLM | [open ↗](https://claims-agent-autonomy-gate.demo.tanglement.ai) | [README](projects/claims-agent-autonomy-gate/README.md) |
| 359 | **clinical-data-platform-change-desk** | An AI proposes the change on a regulated data platform (event streams, warehouse, replicas, agent access). | FastAPI · UI · LLM | [open ↗](https://clinical-data-platform-change-desk.demo.tanglement.ai) | [README](projects/clinical-data-platform-change-desk/README.md) |
| 360 | **cloud-error-budget-release-desk** | A cloud platform team turns reliability into a release decision. | FastAPI · UI · LLM | [open ↗](https://cloud-error-budget-release-desk.demo.tanglement.ai) | [README](projects/cloud-error-budget-release-desk/README.md) |
| 361 | **cloud-service-architecture-reviewer** | A reviewer for the service inventory of a cloud platform on AWS. | FastAPI · UI · LLM | [open ↗](https://cloud-service-architecture-reviewer.demo.tanglement.ai) | [README](projects/cloud-service-architecture-reviewer/README.md) |
| 362 | **couple-shared-memory-privacy-gate** | A product that remembers a couple's whole money life has two hard problems: what each partner is allowed to see, and which of several remembered numbers is the current one. | FastAPI · UI · LLM | [open ↗](https://couple-shared-memory-privacy-gate.demo.tanglement.ai) | [README](projects/couple-shared-memory-privacy-gate/README.md) |
| 363 | **creator-sample-approval-gate** | Brands that sell through creators get a steady stream of requests for free samples, and every approval costs a product and a commission promise. | FastAPI · UI · LLM | [open ↗](https://creator-sample-approval-gate.demo.tanglement.ai) | [README](projects/creator-sample-approval-gate/README.md) |
| 364 | **customer-cluster-incident-triage** | An on-call engineer for single-tenant customer clusters gets an alert and a pile of evidence from one environment: pod states, events, node conditions, a Terraform plan. | FastAPI · UI · LLM | [open ↗](https://customer-cluster-incident-triage.demo.tanglement.ai) | [README](projects/customer-cluster-incident-triage/README.md) |
| 365 | **customer-hosted-vuln-triage** | A DevSecOps engineer receives findings from SAST, SCA, secrets and container scans on every build, and the score alone does not say what to fix first. | FastAPI · UI · LLM | [open ↗](https://customer-hosted-vuln-triage.demo.tanglement.ai) | [README](projects/customer-hosted-vuln-triage/README.md) |
| 366 | **data-api-incident-commander-desk** | A developer-facing REST API sits in front of customers' own Postgres databases. | FastAPI · UI · LLM | [open ↗](https://data-api-incident-commander-desk.demo.tanglement.ai) | [README](projects/data-api-incident-commander-desk/README.md) |
| 367 | **data-pipeline-paved-road-gate** | A data platform works when teams can ship their own pipelines without filing tickets, and the platform still keeps the basics true: encrypted storage, role-based access to PHI, cost tags, an owner, an SLO, alerts that reach that owner, a data contract, backups, and no new work on systems that are being retired. | FastAPI · UI · LLM | [open ↗](https://data-pipeline-paved-road-gate.demo.tanglement.ai) | [README](projects/data-pipeline-paved-road-gate/README.md) |
| 368 | **delivery-bottleneck-finder** | A director of engineering is asked to raise delivery speed and predictability across many teams, and the first question is always the same: where does the time go? | FastAPI · UI · LLM | [open ↗](https://delivery-bottleneck-finder.demo.tanglement.ai) | [README](projects/delivery-bottleneck-finder/README.md) |
| 369 | **deployment-model-rollout-planner** | An enterprise AI platform ships the same release to three kinds of installs: a shared multi-tenant cluster, dedicated single-tenant clusters, and clusters the customer runs (BYOC). | FastAPI · UI · LLM | [open ↗](https://deployment-model-rollout-planner.demo.tanglement.ai) | [README](projects/deployment-model-rollout-planner/README.md) |
| 370 | **devsecops-operating-gate** | An AI proposes the fix for a reliability, supply-chain or agent-security problem. | FastAPI · UI · LLM | [open ↗](https://devsecops-operating-gate.demo.tanglement.ai) | [README](projects/devsecops-operating-gate/README.md) |
| 371 | **dr-drill-rto-rpo-scorecard** | Disaster-recovery automation is only worth having if every drill produces a number someone can trust. | FastAPI · UI · LLM | [open ↗](https://dr-drill-rto-rpo-scorecard.demo.tanglement.ai) | [README](projects/dr-drill-rto-rpo-scorecard/README.md) |
| 372 | **eligibility-271-plain-english-desk** | A dental clinic's eligibility check comes back from the payer as X12 271 segments, which nobody at a front desk can read and a language model reads wrongly in a quiet way: the percentage on a coinsurance segment is what the patient pays, not what the plan pays. | FastAPI · UI · LLM | [open ↗](https://eligibility-271-plain-english-desk.demo.tanglement.ai) | [README](projects/eligibility-271-plain-english-desk/README.md) |
| 373 | **engineering-org-delivery-health-review** | Reviews a team's delivery metrics, AI-assisted development standards and capacity split against an engineering operating bar, and explains the verdict with verified citations. | FastAPI · UI · LLM | [open ↗](https://engineering-org-delivery-health-review.demo.tanglement.ai) | [README](projects/engineering-org-delivery-health-review/README.md) |
| 374 | **enrichment-run-recovery-gate** | An agentic research run fills a spreadsheet: per row it finds a contact, verifies an email, enriches the company, sends outreach and charges credits. | FastAPI · UI · LLM | [open ↗](https://enrichment-run-recovery-gate.demo.tanglement.ai) | [README](projects/enrichment-run-recovery-gate/README.md) |
| 375 | **exploit-proving-code-audit** | Source-code audits drown in findings that are not exploitable and fixes that only block the first payload tried. | FastAPI · UI · LLM | [open ↗](https://exploit-proving-code-audit.demo.tanglement.ai) | [README](projects/exploit-proving-code-audit/README.md) |
| 376 | **export-controlled-mcp-access-guard** | An internal AI agent reaches company data through MCP tools: maintenance manuals, supplier contracts, crew records, flight-test telemetry. | FastAPI · UI · LLM | [open ↗](https://export-controlled-mcp-access-guard.demo.tanglement.ai) | [README](projects/export-controlled-mcp-access-guard/README.md) |
| 377 | **franchise-it-incident-desk** | The IT desk of a franchise network gets tickets from hundreds of locations. | FastAPI · UI · LLM | [open ↗](https://franchise-it-incident-desk.demo.tanglement.ai) | [README](projects/franchise-it-incident-desk/README.md) |
| 378 | **g2p-payout-reliability-gate** | A reliability gate for a digital-payments team that sends government-to-person payments (benefits, refunds, instant pay) over ACH, push-to-card, RTP and FedNow. | FastAPI · UI · LLM | [open ↗](https://g2p-payout-reliability-gate.demo.tanglement.ai) | [README](projects/g2p-payout-reliability-gate/README.md) |
| 379 | **genai-solution-architecture-review-gate** | Reviews an enterprise GenAI solution design against architecture standards (gateway, residency, PII, access control, approval, eval, monitoring, resilience) and explains the verdict with verified citations. | FastAPI · UI · LLM | [open ↗](https://genai-solution-architecture-review-gate.demo.tanglement.ai) | [README](projects/genai-solution-architecture-review-gate/README.md) |
| 380 | **golden-path-mcp-desk** | A platform team's "golden path" is only useful if engineers, and now their coding agents, actually take it. | FastAPI · UI · LLM | [open ↗](https://golden-path-mcp-desk.demo.tanglement.ai) | [README](projects/golden-path-mcp-desk/README.md) |
| 381 | **host-sensor-triage-inbox** | Host sensors (eBPF-style: process starts, outbound connections, module loads) produce a stream of raw events. | FastAPI · UI · LLM | [open ↗](https://host-sensor-triage-inbox.demo.tanglement.ai) | [README](projects/host-sensor-triage-inbox/README.md) |
| 382 | **infra-lifecycle-modernization-gate** | An AI drafts the delivery plan for a migration, consolidation, upgrade or decommission across on-premise and cloud estates. | FastAPI · UI · LLM | [open ↗](https://infra-lifecycle-modernization-gate.demo.tanglement.ai) | [README](projects/infra-lifecycle-modernization-gate/README.md) |
| 383 | **ledger-ai-change-guardrail** | When coding agents write a growing share of the pull requests into a payments backend, the platform team owns the guardrails that keep that change safe. | FastAPI · UI · LLM | [open ↗](https://ledger-ai-change-guardrail.demo.tanglement.ai) | [README](projects/ledger-ai-change-guardrail/README.md) |
| 384 | **loan-income-extraction-abstain-gate** | When income is pulled from a few hundred pages of pay stubs for a loan file, a missing number sends the file to a person, but a wrong number approves or denies a loan on bad data. | FastAPI · UI · LLM | [open ↗](https://loan-income-extraction-abstain-gate.demo.tanglement.ai) | [README](projects/loan-income-extraction-abstain-gate/README.md) |
| 385 | **macos-hunt-verifier** | A threat-hunting desk for a Mac fleet that does not take the model's word for anything. | FastAPI · UI · LLM | [open ↗](https://macos-hunt-verifier.demo.tanglement.ai) | [README](projects/macos-hunt-verifier/README.md) |
| 386 | **patient-record-assembly-gate** | A patient authorizes access to their records at several providers, and the platform assembles them into one longitudinal record and a research dataset. | FastAPI · UI · LLM | [open ↗](https://patient-record-assembly-gate.demo.tanglement.ai) | [README](projects/patient-record-assembly-gate/README.md) |
| 387 | **pe-portfolio-ai-opportunity-ranker** | An applied AI practice for private equity firms starts by choosing the first thing to build in a portfolio company. | FastAPI · UI · LLM | [open ↗](https://pe-portfolio-ai-opportunity-ranker.demo.tanglement.ai) | [README](projects/pe-portfolio-ai-opportunity-ranker/README.md) |
| 388 | **petition-evidence-criteria-mapper** | An extraordinary-ability visa petition is won on its exhibits: the attorney has to show that the client meets enough of eight legal criteria, and every claim has to point at a document. | FastAPI · UI · LLM | [open ↗](https://petition-evidence-criteria-mapper.demo.tanglement.ai) | [README](projects/petition-evidence-criteria-mapper/README.md) |
| 389 | **prior-auth-access-planner** | A specialty prescription is stuck behind three problems at once: the insurer wants a prior authorization (and may already have denied one), the monthly copay is more than the patient can pay, and the next dose is only days away. | FastAPI · UI · LLM | [open ↗](https://prior-auth-access-planner.demo.tanglement.ai) | [README](projects/prior-auth-access-planner/README.md) |
| 390 | **quarterly-capacity-commitment-planner** | A director of engineering runs several teams on a SaaS product: a roadmap, work carried over from last quarter, escalations that eat capacity, new hires who are not productive yet, and a hiring budget. | FastAPI · UI · LLM | [open ↗](https://quarterly-capacity-commitment-planner.demo.tanglement.ai) | [README](projects/quarterly-capacity-commitment-planner/README.md) |
| 391 | **quorum-safe-storage-operator** | A replicated store keeps your data on three servers. When one of them, or a whole data center, fails, the quick fix is often the one that destroys data. | FastAPI · UI · LLM | [open ↗](https://quorum-safe-storage-operator.demo.tanglement.ai) | [README](projects/quorum-safe-storage-operator/README.md) |
| 392 | **realtime-workload-admission-gate** | Checks a multi-cluster Kubernetes service against the paved-path rules before it ships, and explains the verdict with verified citations. | FastAPI · UI · LLM | [open ↗](https://realtime-workload-admission-gate.demo.tanglement.ai) | [README](projects/realtime-workload-admission-gate/README.md) |
| 393 | **renewal-design-failure-mode-gate** | A design doc for a subscription-renewal service gets a failure-mode review before anyone builds it. | FastAPI · UI · LLM | [open ↗](https://renewal-design-failure-mode-gate.demo.tanglement.ai) | [README](projects/renewal-design-failure-mode-gate/README.md) |
| 394 | **robot-fleet-ota-rollout-gate** | Field robots are often offline and a bricked one costs a truck roll, so a firmware rollout has to be sized against the fleet's error budget, not by habit. | FastAPI · UI · LLM | [open ↗](https://robot-fleet-ota-rollout-gate.demo.tanglement.ai) | [README](projects/robot-fleet-ota-rollout-gate/README.md) |
| 395 | **screening-call-scorecard-auditor** | A staffing agency's AI phone agent has just screened a candidate. | FastAPI · UI · LLM | [open ↗](https://screening-call-scorecard-auditor.demo.tanglement.ai) | [README](projects/screening-call-scorecard-auditor/README.md) |
| 396 | **search-change-gate** | A review desk for changes to a search ranker. A change goes in as a small config patch. | FastAPI · UI · LLM | [open ↗](https://search-change-gate.demo.tanglement.ai) | [README](projects/search-change-gate/README.md) |
| 397 | **self-hosted-data-platform-sizing-advisor** | A data platform that runs inside the customer's own network (on premises or in their own cloud account) is cheaper than a SaaS platform for some workloads and not for others. | FastAPI · UI · LLM | [open ↗](https://self-hosted-data-platform-sizing-advisor.demo.tanglement.ai) | [README](projects/self-hosted-data-platform-sizing-advisor/README.md) |
| 398 | **spec-to-agent-task-planner** | Teams that let coding agents build real parts of a product start from a written spec. | FastAPI · UI · LLM | [open ↗](https://spec-to-agent-task-planner.demo.tanglement.ai) | [README](projects/spec-to-agent-task-planner/README.md) |
| 399 | **ssh-agent-change-approval-gate** | An AI agent that connects to servers over SSH can fix a full disk at 3 a.m., and it can also erase the wrong volume. | FastAPI · UI · LLM | [open ↗](https://ssh-agent-change-approval-gate.demo.tanglement.ai) | [README](projects/ssh-agent-change-approval-gate/README.md) |
| 400 | **supply-chain-schema-change-reviewer** | When coding agents write most of the code, the review of a database migration is the part that has to stay sharp. | FastAPI · UI · LLM | [open ↗](https://supply-chain-schema-change-reviewer.demo.tanglement.ai) | [README](projects/supply-chain-schema-change-reviewer/README.md) |
| 401 | **tool-call-policy-interceptor** | Agents fail where they act: a tool call that deletes rows, reads outside its sandbox or mails a confidential file. | FastAPI · UI · LLM | [open ↗](https://tool-call-policy-interceptor.demo.tanglement.ai) | [README](projects/tool-call-policy-interceptor/README.md) |
| 402 | **trade-export-reconciliation-runs** | Two systems should list the same trades. One is your own blotter; the other is a broker's CSV with different column names, $1,234.50 prices, sales written as (300) and tickers in three spellings. | FastAPI · UI · LLM | [open ↗](https://trade-export-reconciliation-runs.demo.tanglement.ai) | [README](projects/trade-export-reconciliation-runs/README.md) |
| 403 | **vision-workflow-spec-builder** | A customer says what they want to inspect and gives a handful of example parts, each with a detector score and a human label. | FastAPI · UI · LLM | [open ↗](https://vision-workflow-spec-builder.demo.tanglement.ai) | [README](projects/vision-workflow-spec-builder/README.md) |
| 404 | **voice-agent-release-rollback-gate** | A voice AI agent is released to a small share of calls first. | FastAPI · UI · LLM | [open ↗](https://voice-agent-release-rollback-gate.demo.tanglement.ai) | [README](projects/voice-agent-release-rollback-gate/README.md) |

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
