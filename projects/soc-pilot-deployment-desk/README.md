# Deployment desk for an AI alert-triage pilot

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://soc-pilot-deployment-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

For the engineer who puts an AI alert-triage service inside a customer's locked-down network.
The app reviews the network, sizes the service, triages sample security alerts and watches for
trouble after go-live.

**Live demo: [soc-pilot-deployment-desk.demo.tanglement.ai](https://soc-pilot-deployment-desk.demo.tanglement.ai)**

All customers, hosts, users and alerts are invented.

![The readiness review of a customer network with its blockers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/soc-pilot-deployment-desk/docs/main.webp)

## Try it

1. On **1. Readiness review**, press **Review Harbor**. It is ready, with one warning about the proxy rewriting TLS.
2. Press **Review Fenwick**. It has 3 blockers. Under Sizing, tick **drop repeat alerts (55%)** and **model only for unclear alerts (30%)**. Workers needed fall from 84 to 12, and the hardware holds 16.
3. Open **2. Triage and case timeline**. Press N04, a backup job that deletes shadow copies: it is benign, and its facts show a change ticket and the backup agent. Press N03, the same deletion after an Office macro: malicious. Press N05: a log line tries to instruct the analyst.
4. Tick **also ask the language model to word the case note** and press an alert again.
5. Open **3. Monitoring**: in week 3 the change-ticket field goes missing and two alarms fire. Then open **4. Eval**.

## Screens

| Screen | What it does |
|---|---|
| 1. Readiness review | Findings with a fix for each, and the sizing sums |
| 2. Triage and case timeline | Verdict, score, facts with points and the first events |
| 3. Monitoring | Four weeks of quality and input health |
| 4. Eval | The rules against "vendor severity is high" on 45 alerts |

## How the AI is kept honest

- **The model only words a note.** Code extracts features, scores them and sets the verdict before the model is asked. The note does not change the verdict, but a person may still be misled by it.
- **The model gets rule facts, not log lines.** The prompt holds the verdict and up to four facts written by the rules. It can still add details that are not in them.
- **Some contradicting notes are flagged.** A note saying benign, false positive or harmless about a malicious verdict is marked as dropped on the page, and so is one saying malicious, attack or compromise about a benign one. Other wordings pass, and notes on unclear verdicts are not checked.
- **A missing ticket field is not a "no".** A backup job alert with no ticket field and a score under 60 goes to an analyst. This covers that one field and case, not other parser changes.
- **Some instruction text counts against the host.** A log line with a listed phrase, such as close the case, adds 30 points. A rewording outside the four phrases adds nothing.

![A triage result with its score, facts and case timeline](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/soc-pilot-deployment-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> R[Readiness checks and sizing]
  G[Seeded alert generator] --> F[Features]
  A --> F
  F --> S[Weighted rules and verdict]
  S -.->|verdict and facts| M[Language model gateway]
  A --> W[Weekly monitoring and eval]
  W --> F
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, pydantic, uvicorn |
| Rules | Plain code in `rules.py`, with thresholds of 60 and 30 |
| Storage | No database. Alerts are generated from fixed seeds |
| Page | One static HTML file |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e ".[dev]"
pytest
python -m socpilot.evaluate
uvicorn socpilot.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to an OpenAI-style endpoint for the note. Without it the page says no gateway is configured.

## Technical details

- **Data:** nine scenarios, five attacks and four look-alikes, built as events like those from a security log system.
- **Limits of the score:** the generator was written next to the rules. A perfect score shows the rules survive variation, not that they would on a real network.
- **Sizing:** it uses stated constants, such as 13 tokens a second on a small CPU model. It is not a benchmark of any hardware.
- **Monitoring:** the parser change is simulated by removing the change-management events from weeks 3 and 4. Precision and recall stay the same.
- **Eval gate:** precision and recall of at least 0.9, and an F1 score at least 0.15 above the baseline.
- **Known fault:** a model reply with null content makes the triage request fail.
