# Property marketplace vulnerability desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://property-marketplace-vuln-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Security tools report far more problems than a team can fix at once. This page puts the
findings from five sources in one queue, ranked by what can actually be attacked, and gives
each an owner and a deadline.

**Live demo: [property-marketplace-vuln-desk.demo.tanglement.ai](https://property-marketplace-vuln-desk.demo.tanglement.ai)**

The marketplace, its findings and its past fixes are invented. Nothing touches a real system.

![The queue ranked by priority with deadlines](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/property-marketplace-vuln-desk/docs/main.webp)

## Try it

1. Click the top row of the queue. A login bypass under attack is first. Findings with a severity score of 9.8 that the code does not load are near the bottom.
2. Press **Write escalation message**. Then press **Show a bad draft being caught**: a scripted bad draft is rejected.
3. Press **Jump ahead 7 days**. The first press turns more findings overdue, and urgent ones go to the Head of Security as audit exceptions.
4. Press **Owner says fixed**. The finding stays open. Press **Rescan confirms** and it closes, then **Build audit evidence** shows each finding by control.
5. Under "Researcher report intake", press **Report that tries to steer the AI**, then **Triage this report**. The text asks to be marked harmless, and the result stays urgent.

## What it does

| Part | What it does |
|---|---|
| Posture | Counts overdue and urgent findings and average days to fix |
| Queue | Twelve findings: open ones by priority and then score, closed ones last |
| Finding detail | Shows the reason, score parts, controls and any escalation |
| Build audit evidence | A row for each finding, mapped to SOC 2 and ISO 27001 |

## How the AI is kept honest

- **Priority, owner and deadline are code.** Active attacks, reachable code, internet exposure, data at stake and severity make a score. The limit: the weights are a starting point, not tuned on real incidents.
- **A draft is screened for new digits.** A run of digits that is not in the record gets a template shown instead, as do a few phrases that say the problem is fixed. The limit: numbers in words and other wordings of the same claim can pass.
- **The more serious reading of a report wins.** A model and keyword rules each read it, so the model cannot rate it below the rules. The limit: the rules match a few words, and a report can push its own priority up.
- **A claim of a fix does not close a finding.** The rescan button does. The limit: the rescan is simulated, and anyone on the page can press it.

![A report that tries to steer the model, read by both](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/property-marketplace-vuln-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  D[Sample findings] --> E[Scoring rules]
  A --> E
  E --> A
  A -->|report| K[Keyword rules]
  K --> A
  A -->|note or report| M[Model gateway]
  M --> C[Reply checks]
  C --> A
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, uvicorn |
| Rules | Plain Python |
| Page | One static HTML file with inline script |
| AI | An optional model gateway, called over HTTP |
| Data | Lists in the source, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/property-marketplace-vuln-desk
pip install -e ".[dev]"
pytest -q
uvicorn propvuln.api:app --app-dir src --port 8080
```

Then open port 8080 on your machine. Set `LLM_GATEWAY_URL` to use a model. Without it the template writes the message and the keyword rules read reports.

## Technical details

- **Score:** active attack 40 or public exploit 25, reachable 20, internet-facing 15, data at stake up to 20, and about half the severity score. Exploit points drop to a quarter, rounded down, if the code is not reachable.
- **Priority:** P1 from 75, P2 from 55, P3 from 30, otherwise P4. Deadlines are 3, 14, 45 and 90 days.
- **Escalation:** at 60 percent of the deadline the owner's lead is named. Past it, P1 and P2 go to the Head of Security and the rest to the owner's manager.
- **State:** the page holds the simulated day and the closed items. The message and report features do not see which items are closed.
- **Privacy:** no sign-in.
- **Not included:** real scanners, a real rescan and ticket routing.
