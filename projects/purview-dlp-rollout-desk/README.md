# DLP rollout desk: from audit to enforcement

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://purview-dlp-rollout-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063)](https://docs.pydantic.dev/)

Rules that stop data leaks usually start by only watching. Turning on blocking too early
stops people doing their jobs. This app replays two weeks of events against each setting
and says whether the rule is ready for the next step.

**Live demo: [purview-dlp-rollout-desk.demo.tanglement.ai](https://purview-dlp-rollout-desk.demo.tanglement.ai)**

The people, files and events are invented.

![Coverage by channel and the untuned first policy](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/purview-dlp-rollout-desk/docs/main.webp)

## Try it

1. Press **Reset all**, then the **USB and removable media** row. Under **Replay of the audit events**, precision is 26% and "Promote to Policy tip" is greyed out.
2. Press **Suggest tuning**. Two exceptions are ticked, **Minimum matches** becomes 2 and precision rises to 92%.
3. Press "Promote to Policy tip". Type a name of three or more characters in **Business owner for exceptions**, then press "Promote to Block with override".
4. Type a sentence of ten or more characters in **Rollback trigger**. The gate to Block fails on precision. Press **Suggest tuning** again, then "Promote to Block".
5. Press **Draft user message**, then **Download handoff runbook**, then **Roll back**.

## What it does

| Part | What it does |
|---|---|
| Baseline and roadmap | Nine channels, which have a policy, and a suggested order of work |
| Suggest tuning | Searches match count, confidence and exceptions for a setting that meets the numeric limits |
| Replay of the audit events | Precision, false positives, leaks not matched and impact by department |
| Gate | The checks for moving up one stage |
| What the user sees | A draft message for the employee at this stage |
| Download handoff runbook | Owner, exceptions, rollback trigger and triage steps |
| New-DlpCompliancePolicy | PowerShell text for the current setting, to be reviewed before use |

## How the AI is kept honest

A model only words the employee message. Code computes the replay and the gate.

- **The gate is computed by rules.** It weighs precision and interrupted work, and at later steps missed leaks, a named owner and a rollback trigger. The limit: the stage is kept in the browser, and the server does not record or refuse a promotion.
- **Tuning shows its cost.** Each setting reports the false positives and the leaks it no longer matches. The limit: which events are leaks is written into the invented data.
- **A model message is screened.** A message that fails simple text checks, such as one on length, is replaced by a template. The limit: the screen does not check the facts in the text.
- **A template covers a missing model.** With no gateway, or an HTTP error from it, a template is shown and labelled. The limit: the template is the same shape for each rule.

![The gate to Block with its checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/purview-dlp-rollout-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser keeps the stage] --> A[FastAPI app]
  A --> R[Replay of invented events]
  R --> G[Gate checks]
  A --> X[PowerShell and runbook text]
  A -.->|message only| M[LLM gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Screen | One HTML page with its own script |
| Model | Optional, through an LLM gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/purview-dlp-rollout-desk
pip install -e ".[dev]"
pytest
uvicorn dlprollout.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to have a model write the message.

## Technical details

- **Data:** 14 days of events from a fixed seed, for five policies.
- **Gate levels:** precision of 50%, 80% and 95% for the three steps up. The other limits also tighten. They are example values.
- **PowerShell:** generated text. Nothing is run or connected to a real tenant, and custom data types must be created first.
- **Privacy:** the model is sent the rule name, data type, outcome and owner role, and the visitor's network address travels with the request.
- **Not included:** sign-in, a server-side record of promotions and real telemetry.
