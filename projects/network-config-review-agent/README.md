# Check a node's network rules before changing them

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://network-config-review-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A single wrong firewall rule on a server can cut off name lookups or let one customer reach
another's database. This app sends test packets through a copy of the rules, finds what is
broken, proposes a change with a way back, and waits for a person to approve it.

**Live demo: [network-config-review-agent.demo.tanglement.ai](https://network-config-review-agent.demo.tanglement.ai)**

All node snapshots are invented.

![A finding with the flows it breaks and the proposed change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/network-config-review-agent/docs/main.webp)

## Try it

1. Press **DNS blocked**. One finding appears: pods cannot reach the cluster's name service. Two of the flows that must hold fail.
2. Press **Open recommendation**. Read the two new rules and the rollback plan. **Apply (simulated)** is greyed out until you press **Approve**. Approve, then apply, and the finding goes away.
3. Press **Isolation hole**. A debug rule lets traffic pass before the rule that should drop it.
4. Press **Healthy node**. Nothing is proposed.
5. Under **More scenarios**, pick the two problems on a 2 GB node. The bigger connection table is blocked: about 380 MB against a budget of 102 MB.

## Screens

| Screen | What it does |
|---|---|
| Review | Findings, the flows that must hold, the proposed change and the snapshot |
| Trace a packet | Follows one first packet through routing and the rule chains |
| Bring your config | Takes a snapshot you paste, in the same format as the samples. Some unusual ones end in an error |
| Audit | Lists approvals, rejections and applied changes, each linked by a hash to the one before |
| Eval | Scores ten seeded snapshots against stored answers |

## How the AI is kept honest

- **Code finds the problems and the model explains.** Packet paths, thresholds and changes are computed by rules. A model reply is dropped if it has digits that are not in the facts. Its wording is not checked.
- **A change is simulated before you decide.** The changed snapshot is checked against the eight flows again, and the page says whether the fix was verified.
- **A change that breaks one of the eight flows is blocked.** So is a connection table that would grow by more than about 5% of memory. A change that fails to clear its finding is marked, but not blocked.
- **Approval comes before apply.** The service refuses to apply an unapproved change. There is no sign-in, and the approver name is free text.
- **A finding points at lines.** Press the evidence to jump to the line in the snapshot.

![A change blocked by the memory budget](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/network-config-review-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI service]
  A --> P[Snapshot parser]
  P --> S[Packet simulator]
  S --> C[Checks and proposed change]
  C --> S
  C --> H[Approval and audit]
  A -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python 3.11+, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Model | Optional, through a gateway address in `LLM_GATEWAY_URL` |
| State | In memory, one review per browser session |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer with the venv module.

```bash
cd projects/network-config-review-agent
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m netreview.evaluate
uvicorn netreview.api:app --port 8030
```

Then open http://127.0.0.1:8030. The evaluate command rewrites `eval-report.md`.

## Technical details

- **Input:** a text snapshot with the sections `### node`, `### ip route`, `### sysctl` and `### iptables-save`. Only the filter and nat tables are read.
- **Simulator:** nat PREROUTING, routing, filter, nat POSTROUTING. It follows the first packet of a flow and reads connection state from `--ctstate`.
- **Rollback plan:** snapshot commands, a timer command meant to undo the change after 300 seconds, probes and inverse commands. They are printed, not run.
- **Limits:** the newest 200 sessions are kept with up to 30 explanations for each analysis. A restart clears them.
- **Not included:** a real node, a separate IPv6 rule set and sign-in. Read the printed commands before using them, above all for a pasted snapshot.
