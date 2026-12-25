# Cloud security fixes: what an agent may do alone

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fleet-posture-remediation-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team that runs servers has a long list of security problems to fix, and some fixes are too
risky to hand to a machine. This demo lists the problems in a pretend fleet, splits them into
fixes an agent applies and decisions for a person, and checks that split in code.

**Live demo: [fleet-posture-remediation-agent.demo.tanglement.ai](https://fleet-posture-remediation-agent.demo.tanglement.ai)**

The fleet and its problems are invented, and every apply is simulated.

![Inventory and findings for the pretend fleet, with who fixes what](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fleet-posture-remediation-agent/docs/main.webp)

## Try it

1. Press **Run inventory**. The page lists six assets, one of them outside Terraform, and eight findings.
2. Press **Ask the agent (model)**. The page shows where the answer came from, a PASSED or BLOCKED mark, and the result of each check.
3. Press **Use the rule planner**, then **Approve**. You get a record with each command and its rollback note, and the audit log.
4. Press **Force it: let the agent fix everything**. It is blocked, and pressing **Approve** shows why it cannot go through.
5. Press **Same fleet, agent is read-only**, then **Use the rule planner**. All eight findings go to a person.

## What it does

| Part | What it does |
|---|---|
| Pick a run | Choose a ready-made scenario, or set the fleet, the agent's write access and a ticket text |
| Inventory and posture | Lists assets, open findings and why a finding needs a person |
| Who fixes what | Asks the model or the rules, or forces a bad split, then shows the checks |
| Remediation record and audit log | Shows the approved record and the last approvals |
| Evaluation | Runs labelled cases against the analysis, the checks and the rule planner |

## How the AI is kept honest

- **Code checks the split after the model answers.** Six checks cover invented or dropped findings, access changes, validator restarts, irreversible actions and the agent's own access. A split that fails one cannot be approved. There is no login on that approval.
- **The model only sorts finding ids.** Commands and rollback notes come from a fixed table in the code, not from the reply. Its short summary line is not checked, only cut at 300 characters.
- **Ticket text does not reach the checks.** The model reads the ticket and is told to treat it as data. The checks and the rule planner do not read it. A ticket can still sway the model into sending safe fixes to a person.
- **A rule planner stands in.** It answers when no gateway is set, when the gateway returns an HTTP error or marks its reply offline, or when the model's last reply cannot be read. A reply of an unexpected shape can cause an error instead.

![A forced split blocked, with the failed checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fleet-posture-remediation-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Rule planner]
  A -->|optional| G[Model gateway]
  R --> C[Six checks in code]
  G --> C
  P[Forced split] --> C
  C -->|passed| O[Record]
  O -->|Approve| L[Audit log in memory]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, served by Uvicorn |
| Page | One static HTML file with its own script |
| AI | An optional gateway with a `/v1/chat/completions` route, set by `LLM_GATEWAY_URL` |
| Storage | No database, proposals and the audit log live in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. A model is optional. Without `LLM_GATEWAY_URL` the rule planner answers.

```bash
pip install -e ".[dev]"
python -m pytest -q
python -m fleetposture.evaluate   # exits 1 if a labelled case fails
uvicorn fleetposture.api:app      # http://127.0.0.1:8000
```

To use a model, set `LLM_GATEWAY_URL` to your gateway before starting the app. The request carries no key and no model name.

## Technical details

- **Privacy:** when a model is asked, what goes to the gateway includes the finding ids with their AUTO or PERSON mark, the ticket text (cut to 400 characters), on a second try the reason the first answer failed, and the visitor address from the request.
- **No accounts:** there is no login. The audit log is shared by all visitors, holds up to 50 entries and shows the last five. Approving a proposal that is still in the log adds nothing.
- **Audit entries** hold the proposal id, its source and the split with its summary line. They have no time and no approver.
- **Memory:** the app keeps the last 200 proposals. A restart clears them and the audit log.
- **Data:** the fleets and findings are fixed sample data in `domain.py`. Approving a split does not change them.
- **Tests:** the evaluation scores the offline paths, not the live model.
- **Not included:** no connection to a cloud account or a cluster. The page does not run any of the commands it prints.
