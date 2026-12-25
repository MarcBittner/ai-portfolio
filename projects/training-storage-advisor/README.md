# Training Storage Advisor

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://training-storage-advisor.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams that train AI models pay for graphics processors that sit waiting when storage is slow. This app studies a simulated cluster, finds what wastes time or money, and proposes each change with its cost, its effect and safety checks.

**Live demo: [training-storage-advisor.demo.tanglement.ai](https://training-storage-advisor.demo.tanglement.ai)**

The cluster and its prices are invented. Applying a change only changes the simulation.

![The cluster's cost figures and the list of findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/training-storage-advisor/docs/main.webp)

## Try it

1. Press **1. Analyze the cluster**. Five findings appear, led by a dataset on slow storage that leaves $18,496 a day of processor time idle.
2. Press **2. Open the big change (blocked)**. Moving 64 TB to flash fails two checks: change size and destination headroom. **Approve** is switched off.
3. Press **3. Fix it in safe steps**. A first wave of 32 TB passes. Press **Approve**, then **Apply (simulated)**. The second wave now shows as blocked. Open the finding that begins "Demote eval-archive-2025", approve and apply it, and the second wave passes. The proposed capacity order falls from 130 TB to 80 TB.
4. Press **4. Checkpoint retention simulator**, then **Use recommended**. Saved checkpoints go from 96 (80.64 TB) to 18 (15.12 TB), with at most 6 hours between them.
5. Press **5. Show the eval** to see precision and recall for each kind of finding.

## What it does

| Part | What it does |
|---|---|
| Cluster now | Idle processor cost, storage bill, days until flash is 95% full, tiers and datasets |
| Findings | Starved datasets, small files, idle data, excess checkpoints and capacity running out |
| Proposed change | A diff, the computed effect, the safety checks, an explanation, then approve and apply |
| Audit log | Approvals, applied changes and some refusals, for your browser tab |
| Checkpoint retention simulator | Count, size, cost and worst gap for a keep policy you choose |
| Your own dataset | A speed and cost check on one dataset that you describe |
| Eval | Scores the findings on generated clusters with planted faults |

## How the AI is kept honest

- **Code computes the findings, and the model only words the explanation.** Throughput, cost, forecast and retention are plain functions. The limit: each storage tier is a few numbers, far simpler than a real system.
- **A model reply is screened for new figures.** A reply that adds a figure such as 77 is replaced by computed text. The limit: beside a correct figure, single digits and numbers written as words pass. Meaning is not checked.
- **A change that fails a check is refused approval.** Apply also needs an earlier approval. The limit: there is no sign-in, and the server runs no safety or approval check on the list of applied changes your page sends.
- **Findings are worked out again after each change.** That is why a wave that fails the headroom check can pass after space is freed. The limit: the advisor plans one step at a time and does not search for the best order.

![The blocked move, its two failed checks and the smaller first wave](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/training-storage-advisor/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> V[advise.py: findings and checks]
  V --> S[sim.py: throughput, cost, retention]
  A --> D[data.py: invented cluster]
  A --> E[explain.py: number check]
  E --> L[llm.py] -->|LLM_GATEWAY_URL| M[Model gateway]
  A --> Q[evaluate.py]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file, no build step |
| State | approved changes and audit entries in memory, no database |
| AI | A chat completions request to a gateway you configure |
| Tests | pytest |

## Run it

Needs Python 3.11 or later and bash. Run these from this project's folder.

```bash
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Open http://127.0.0.1:8021. For model explanations, set `LLM_GATEWAY_URL` to a gateway that serves `/v1/chat/completions` and picks the model. Without it, the explanation is computed text.

## Technical details

- **The simulation:** a dataset's demand is split across tiers, capped by metadata rate times file size, then tier bandwidth is shared. Idle cost per day is processors times 24 hours times hourly price times the shortfall.
- **The checks:** a promotion, demotion or repack moves at most 50 TB and leaves the destination at most 90% full. A move to cold storage also needs no active reader. A retention change must keep the last 3 and leave gaps of at most 6 hours.
- **The forecast:** the growth rate over 30 days of flash use, applied to current use. On the cluster, an order is proposed when flash reaches 95% sooner than the 42-day lead time.
- **Privacy:** with the explanation box ticked and a gateway set, the computed facts and your network address are sent to it.
- **Eval:** the seeded cluster plus 60 generated ones. The generator was written alongside the detectors, so it guards against regressions and is not a benchmark.
- **Sessions:** the server keeps audit logs for 300 browser sessions, and a restart clears them.
- **Not included:** reading real telemetry, or changing a real storage system.
