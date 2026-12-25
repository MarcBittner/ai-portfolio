# Dev Environment Platform Ops

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://dev-environment-platform-ops.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team that runs developer workspaces needs to know what is broken, out of date or wasting
money. This app looks over a simulated platform, proposes fixes with safety checks, and
explains why a workspace failed to start.

**Live demo: [dev-environment-platform-ops.demo.tanglement.ai](https://dev-environment-platform-ops.demo.tanglement.ai)**

The platform, its workspaces, logs and prices are all invented. Applying a change is a simulation.

![Findings and a blocked change with its blast-radius checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dev-environment-platform-ops/docs/main.webp)

## Try it

1. Press **1. Analyze the platform**. Five findings appear, the cluster upgrade first.
2. Press **2. Open the big rebuild (blocked)**, then **Approve**. It is refused: 18 workspaces rebuilt, limit 12. The audit log records it.
3. Press **3. Fix it in safe steps**. A rebuild of 9 workspaces with no live session passes. Press **Approve**, then **Apply (simulated)**. Drifted workspaces go from 18 to 9.
4. Press **4. Diagnose a broken workspace**. The cause is an image pull rate limit, with lines 3, 5 and 6 of the log quoted.
5. Press **5. Show the eval**. A table gives precision and recall for each kind of finding.

## What it does

| Part of the page | What it does |
|---|---|
| Platform now | Drift, failed starts, idle cost, support days, keys and unsigned files |
| Findings | Proposed fixes, most urgent first |
| Proposed change | The diff, the computed effect and the checks |
| Audit log | Approvals, simulated applies and most refusals |
| Diagnose a broken workspace | Reads a sample or pasted log and Terraform plan |
| Eval | Scores the detectors and the log diagnosis |

## How the AI is kept honest

- **Rules pick the cause; the model writes only the explanation.** The cause and quoted log lines stay above it. What the model says is not checked for meaning.
- **Model figures are checked only roughly.** Single digits, numbers in words and right numbers used wrongly can pass.
- **A change that fails a check cannot be approved, and apply needs approval.** There is no sign-in. The page also sends the list of applied changes, which the server replays without checking approval or the safety checks.
- **Some plan replacements are flagged as data loss.**

![A diagnosis with the log lines that prove the cause](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dev-environment-platform-ops/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[HTML page] --> A[FastAPI app]
  A --> S[Seeded platform model]
  A --> R[Detectors and blast-radius checks]
  A --> D[Log and plan rules]
  R --> E[Explanation and figure check]
  D --> E
  E -.-> M[Model service]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, uvicorn |
| Data | Built in code and held in memory |
| AI | A `/v1/chat/completions` service set in `LLM_GATEWAY_URL`; the code names no model |
| Page | One static HTML page, no build step |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Without a model service, the computed text is shown.

```bash
cd projects/dev-environment-platform-ops
./run.sh setup
./run.sh test
./run.sh eval
export LLM_GATEWAY_URL=      # optional: address of the model service
./run.sh serve
```

Then open port 8022.

## Technical details

- **Detectors:** five kinds: cluster support under 60 days, old keys or unsigned files, a template failing 10% or more of starts with image pull limits as the largest cause, workspaces on a version other than git's, and idle compute where a 4 hour autostop would save $100 a month or more.
- **Checks:** depending on the change, they include rebuild count, live sessions, version skew, add-on versions, node group share, release in flight and a dry run result.
- **Diagnosis:** five log patterns. The one matching most lines wins, ties go to the earlier rule, and lines starting with # are skipped.
- **Eval:** the seeded platform, 60 generated ones and 100 labelled log snippets. The same authors wrote the generators and detectors, so it guards against regressions and is not a benchmark.
- **What leaves the app:** with a service set and the box ticked, the change facts, or the cause, suggested fix, up to four quoted log lines and plan details. Fixed instructions and a caller address go too.
- **State:** approvals and audit entries are in memory for the latest 300 sessions.
