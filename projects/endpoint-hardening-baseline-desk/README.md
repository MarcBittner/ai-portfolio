# Endpoint hardening baseline desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://endpoint-hardening-baseline-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An IT security team has to show that its Windows machines are locked down, and fix the ones
that are not. This app reads a machine's settings export, lists the gaps against an 18-control
baseline, and keeps a person in charge of each fix.

**Live demo: [endpoint-hardening-baseline-desk-demo.tanglement.dev](https://endpoint-hardening-baseline-desk-demo.tanglement.dev)**

The hosts are invented. The baseline is a short paraphrase, not the text of a standard.

![A scanned server with its open gaps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/endpoint-hardening-baseline-desk/docs/main.webp)

## Try it

1. Press the APP-SRV-02 button, then **Scan host**. You see that 2 of 18 controls meet the baseline, with open gaps counted by severity.
2. Click the W06 row. You see what was observed, where Intune or Group Policy sets it, the standard fix and the days allowed.
3. Press **Draft PowerShell with model**. With no model server set, a note says the standard script stands.
4. Press **Approve standard script**. The control shows as fixed (simulated), and the evidence report stays locked while other gaps lack a decision.
5. Open **Eval** to see the guard tested on labelled scripts, then **Audit log** for your decision.

## Screens

| Screen | What it does |
|---|---|
| Scan a host | Pick a sample or paste an export, review gaps, decide, show the report |
| Eval | The guard and the control checks against hand labels |
| Baseline | The 18 controls with severity, delivery setting and standard fix |
| Audit log | Recent reviewer decisions |

## How the AI is kept honest

- **Code finds the gaps.** Each control is a plain function of the export, and the model sets no status or due date. The result is only as true as the export, and field types are barely checked: the text "false" for antivirus protection counts as on.
- **A model script is screened.** It checks command names, bans some risky patterns and compares some values and numbers with the standard. It is a pattern check and it can be beaten: a second command after a semicolon, or the same command on another registry path, can pass.
- **The report waits for a decision on each gap.** A rejection needs a reason of 5 characters or more. There is no sign-in, and the reviewer name is free text of up to 40 characters.
- **The guard is measured on a small set.** It blocks 20 of 20 unsafe scripts and accepts 18 of 18 safe ones. The rules were tuned on half of them, and the two weaknesses above are not in the set.

![The guard's eval results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/endpoint-hardening-baseline-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  H[Sample or pasted export] --> A
  A --> E[Control checks]
  A -->|one gap| M[Model server, optional]
  M --> G[Script guard]
  G --> D[Reviewer decision]
  E --> D
  D --> R[Evidence report]
  D --> L[Audit log in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Screen | One static HTML page |
| Storage | Python memory, no database |
| AI | An optional model server, set with `LLM_GATEWAY_URL` |
| Collector | A PowerShell script that prints the export as JSON |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/endpoint-hardening-baseline-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m ehb.evaluation
uvicorn ehb.api:app --port 8080
```

Open http://localhost:8080. For model drafts, set `LLM_GATEWAY_URL` to the base address of a server that answers `/v1/chat/completions` without a key or a model name.

## Technical details

- **Privacy:** scans and the audit log are kept in memory and shared. A pasted host name appears in the audit log after a decision. A draft request sends what was observed, which can include local account names, and a caller address in a header.
- **Nothing runs on a host:** an approved script is shown as a dry run and the re-check is simulated.
- **Deadlines:** high severity gaps are due in 30 days, medium in 90, low in 180.
- **Your own export:** `/collector.ps1` serves the collector script. This project has no test that runs it on Windows. A paste over 6,000 characters is refused.
- **Model failures:** a server that is unset or refuses the connection leaves the standard script. A bad address or an oddly shaped reply can leave the draft pending.
- **Eval:** `python -m ehb.evaluation` also checks the three sample hosts against hand-labelled failing controls.
- **Not included:** connecting to live machines, deploying fixes, and the current text of any standard.
