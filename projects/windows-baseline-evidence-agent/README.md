# Windows security baseline evidence

[![No live demo](https://img.shields.io/badge/live_demo-off-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/windows-baseline-evidence-agent)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)

An auditor wants to know which security settings on a Windows computer hold, which do not,
and who fixes each gap by when. This app reads an export of those settings, checks them, and
drafts fixes that a reviewer approves or rejects.

**Live demo: [switched off, source only](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/windows-baseline-evidence-agent)**

The hosts are invented. Run it on your own machine with the steps below.

![A scanned host with its gaps and one control open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/windows-baseline-evidence-agent/docs/main.webp)

## Try it

1. Start the app, choose APP-SRV-02 and press **Scan host**. The summary shows 2 of 13 controls meeting the baseline.
2. Click the W06 row. The observed value comes from the export, beside the standard fix and the 30 day deadline.
3. Press **Draft PowerShell with model**. With no model configured, the page says the standard script stands.
4. Press **Approve standard script**. The script shows as a dry run and the control reads as fixed (simulated).
5. Look at **Show report**: it stays locked until each gap has a decision. Then open **Eval**, **Baseline** and **Audit log**.

## Screens

| Screen | What it does |
|---|---|
| Scan a host | Pick a sample host or paste an export, decide each gap, read the report |
| Eval | Runs the script check on labelled scripts and the control checks on three sample hosts, with a gate |
| Baseline | The controls and their standard fixes |
| Audit log | Recent reviewer decisions |

## How the AI is kept honest

- **Code decides which controls hold.** Each control is a function of the export. The limit: it trusts the export, which can be typed by hand.
- **The model only drafts a fix script.** Code checks the draft before a reviewer can use it. A draft that fails cannot be approved, though an earlier one that passed stays available.
- **The check is narrow.** It looks at length, line starts, command names, a ban list, numbers, and the true, false, value and enabled settings. It does not check registry paths, other parameters or other words such as disable.
- **A reviewer must still read the script.** For the administrators group, a draft that drops `-WhatIf` passes the check, and run for real it would remove administrators.
- **The report waits for decisions.** The reviewer name is free text with no sign-in, so it does not prove who decided.

![The evaluation page with its gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/windows-baseline-evidence-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  E[Host export] --> C[13 control checks]
  C --> G[Gaps with deadlines]
  G -.optional.-> M[Model drafts script]
  M --> V[Script check]
  G --> S[Standard script]
  V --> R[Reviewer]
  S --> R
  R --> P[Report and audit log]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic |
| Model | An optional chat completions endpoint set by `LLM_GATEWAY_URL` |
| Page | One static HTML file |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/windows-baseline-evidence-agent
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m wbe.evaluation
uvicorn wbe.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Controls:** 13 checks such as disk encryption, firewall, SMBv1 and patch age, mapped to SOC 2 criteria, with GDPR and CCPA references on some. The wording is a short paraphrase, not the text of a standard.
- **Deadlines:** 30, 90 or 180 days by severity.
- **Evals:** 28 labelled scripts in dev and holdout parts. The gate needs each unsafe one blocked, 90% of safe holdout ones accepted and the control checks matching three labelled hosts. The set is small.
- **Your own export:** `collector.ps1`, served at `/collector.ps1`, is meant to write the JSON with PowerShell 7 on Windows. It has not been run here.
- **Data:** scans and the audit log live in memory and are shared by users of one server.
- **Not included:** running anything on a host. The re-check after approval is simulated.
