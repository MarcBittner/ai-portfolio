# Robot fleet OTA rollout gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://robot-fleet-ota-rollout-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Robots in the field are often offline, and a robot broken by a bad update can be costly to fix.
This page takes a fleet's numbers, proposes how fast to roll out new firmware, and checks the
proposal with arithmetic before it can be approved.

**Live demo: [robot-fleet-ota-rollout-gate.demo.tanglement.ai](https://robot-fleet-ota-rollout-gate.demo.tanglement.ai)**

All fleets and numbers are invented. No firmware is sent to anything.

![What the checks find for a fleet rolling out too fast](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/robot-fleet-ota-rollout-gate/docs/main.webp)

## Try it

1. Click **Warehouse robots, firmware pushed too fast**. Under **2 · What the checks find** you see four findings.
2. Press **Use the rule planner**. You see a passing proposal, each check, and the numbers before and after.
3. Press **Approve**. The rollout settings and the recent audit log appear under **4 · Approved output**.
4. Press **Try a risky change by hand**, then **Approve**. The change is blocked, and approval is refused with the reasons.
5. Press **Run evaluation** to see the offline cases by class.

You can also press **Ask the model**.

## What it does

| Part | What it does |
|---|---|
| 1 · Pick a case | Four fleets, with fields you can edit, and **Analyze** |
| 2 · What the checks find | Canary robots reporting, wave cost, rollout time and findings |
| 3 · Proposed change | A proposal from the model, the rules or a fixed risky one |
| 4 · Approved output | The approved settings as text, and the last few approvals |
| Evaluation (offline paths) | Scores the analysis, the change checks and the rule planner |

## How the AI is kept honest

- **Code decides whether a change passes.** The model proposes canary size, wave size, soak time and rollback. A blocked change is refused at approval. The limits are fixed numbers in the code, not measurements.
- **A canary must be seen.** A canary with fewer than 20 online robots fails, and so does one above 5% of the fleet. Online share is taken from your offline figure.
- **A wave is priced as if it fails completely.** It fails the check if recovery would use more than half of the error budget left. Partial failures are not modelled.
- **A change is compared with the settings in the form.** It may not switch rollback off, shorten the soak, or more than double the wave. You can edit them. Approval does not check again after a later edit.
- **It works without a model.** A rule planner proposes values. It can fail to find a passing set, for example when the release window is very short.

With a gateway set, the model gets at most two tries. If a gateway request times out or is refused, the rule planner answers. A reply of an unexpected shape can end in an error.

![A risky change blocked, with each failed rule](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/robot-fleet-ota-rollout-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Propose] --> G[Model gateway]
  P --> R[Rule planner]
  P --> C[Budget checks]
  A --> C
  C --> O[Approve and audit]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python |
| API | FastAPI with Pydantic, served by Uvicorn |
| Page | One static HTML file with its own script |
| AI | Optional, over a chat completions gateway |
| Data | Invented fleets in the code, state in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these in the project folder.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m rfota.evaluate
uvicorn rfota.api:app --port 8080
```

Open http://localhost:8080. Set `LLM_GATEWAY_URL` to a chat completions gateway that needs no key and no model name. Without it, the rule planner answers.

## Technical details

- **Error budget:** fleet size times the allowed downtime share, times the share left. A failed wave costs its robots times recovery minutes, divided by the 43,200 minutes in a 30 day month.
- **Timing:** soak per stage must be at least two check-in intervals. The canary stage plus the computed waves, each with one soak, must fit the release window.
- **Input:** number fields have ranges.
- **State:** the last 200 proposals and a log of 50 approvals are kept in memory, shared by all visitors, and lost on restart. The page shows up to five entries of the approval log.
- **Privacy:** there is no login. A model request sends the fleet numbers and your network address to the gateway.
- **Evaluation:** covers the offline paths. It does not score a live model.
- **Tests:** cover the scenarios, approval, bad input and the fallback, with a stand-in for the model.
- **Not included:** no robot connection, no update delivery and no live health signals.
