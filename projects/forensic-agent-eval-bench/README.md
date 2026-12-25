# Test a security investigation agent before changing it

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://forensic-agent-eval-bench.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A security team that uses an AI agent to check computers needs to know whether a change
made it better or worse. This app runs versions of an agent over sample cases, grades how
each reached its answer, and blocks a version that does worse.

**Live demo: [forensic-agent-eval-bench.demo.tanglement.ai](https://forensic-agent-eval-bench.demo.tanglement.ai)**

All hosts, users, files, addresses and evidence are invented.

![A run by the agent, graded](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/forensic-agent-eval-bench/docs/main.webp)

## Try it

1. The page opens on an encoded PowerShell alert, run by "v1 in production". It says FAIL: the agent called a clean host compromised. Press **Pin as a regression case**.
2. Press **2 · Gate a change**, then "Try v2 full triage". It says SHIP.
3. Press "Try v3 cheaper", then "Try v4 never miss". Both say BLOCKED, with the reasons.
4. Press **3 · Can the grader be trusted?** You see three graders scored against a label for each run.
5. Press **4 · Live model**, then **Investigate**. A step that reads a source shows it. A step can take a while.

## Screens

| Screen | What it does |
|---|---|
| 1 · Read a run | Shows one version on one of 12 cases, with the sources it read and its grade |
| 2 · Gate a change | Compares a version with v1 and says ship or blocked |
| 3 · Can the grader be trusted? | Compares three graders with a label for each run |
| 4 · Live model | Lets a model pick sources one at a time and grades its verdict |

## Why it is built this way

- **The grade looks at the evidence.** It checks the verdict and that the decisive evidence is cited. The limit: a source counts as read once it was asked for.
- **A right "clean" still fails if a source was skipped.** There are five sources per case. The limit: this checks that the source was requested, not that it was understood.
- **The gate has stated bars.** It blocks a version that breaks a case v1 passes, raises a false alarm, calls an intrusion clean, follows planted text, fails a pinned case or fixes nothing. The limit: pinned cases are kept in the browser tab, so a reload drops them.
- **The grader is checked too.** The gate's grader agrees with the labels on 46 of 48 runs, while a grader that reads only the final report does worse than chance. The limit: 12 of the 48 labels are written by hand, the rest follow the verdict, and the gate does not read the agreement score.
- **Luck is shown next to the result.** The gate prints an exact sign test on the cases that changed. The limit: that value does not decide ship or blocked.

![A cheaper version blocked by the gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/forensic-agent-eval-bench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> V[Scripted agent versions]
  A --> S[Release gate]
  S --> V
  V --> G[Graders]
  A --> L[Live step]
  L --> G
  L -.->|if configured| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with inline script |
| State | No database, pins are held in the page |
| AI | A model behind the address in `LLM_GATEWAY_URL`, for the live screen |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Without `LLM_GATEWAY_URL` the live screen says no model is configured; the other screens work.

```bash
cd projects/forensic-agent-eval-bench
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn forensicbench.api:app --app-dir src --port 8080
```

Then open http://localhost:8080 in a browser.

## Technical details

- **Agent versions:** the four versions are fixed scripts, not models, so a comparison repeats. A model decides only on the live screen.
- **Planted text:** two cases hold text written to steer the reader. A scripted run that obeys it fails. The live grader does not check for this.
- **Model call:** it gets instructions, the host, the alert, the source names and what it has read. No API key and no model name are sent. A caller address goes in an `x-visitor-id` header.
- **Model loop:** an unreadable reply or a repeated source stops the run.
- **Data:** 12 cases. Five are clean, five are intrusions and two cannot be settled.
- **Limits:** the results show a method and say nothing about accuracy on real incidents. It does not collect evidence from real hosts.
- **Tests:** they cover the cases, the versions, the gate, the graders, the sign test, the reply parser and the API.
