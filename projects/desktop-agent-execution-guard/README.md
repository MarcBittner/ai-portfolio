# Desktop Agent Execution Guard

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://desktop-agent-execution-guard-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security team must decide whether an AI agent may work inside a desktop program, such as a
design or coding tool, on a computer with valuable files. This demo shows three checks they
could ask for: of the app's settings, of the agent's permissions, and of each action it takes.

**Live demo: [desktop-agent-execution-guard-demo.tanglement.ai](https://desktop-agent-execution-guard-demo.tanglement.ai)**

The files, the settings and the addresses are invented. The agent is a script: no real file is read and nothing is sent.

![The desktop app review of a weak sample, with the verdict and the findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/desktop-agent-execution-guard/docs/main.webp)

## Try it

1. The first tab opens with a weak sample already in the box. Press **Review**. The verdict is "BLOCK RELEASE", and each finding shows the evidence and a fix.
2. Open **2 · Windows sandbox plan** and press `run_script`. A write to a startup location, open network access and two command shells are refused, and the rest is written out as a plan.
3. Open **3 · Agent runtime guard** and press **A document tells the agent to email the design out**. The document is marked as untrusted and the email is denied.
4. Press **Agent exports a file: needs approval**, then **Approve**. Then press **Tamper with one entry**. The audit chain reads as broken.

## What it does

| Part | What it does |
|---|---|
| Desktop app review | Ten text rules over Electron code: settings that widen what a compromised page can reach |
| Windows sandbox plan | Turns what a tool asks for into a restricted plan, with reasons for what it leaves out |
| Agent runtime guard | Runs a scripted agent with scopes, approvals, redaction and an audit log |

The plan is written out and not applied to any machine.

## Why it is built this way

- **A write, a network call or a command does not run without your yes.** In the guard, such a step is denied if its scope was not granted or earlier tool output looked like instructions. Otherwise it stops for your yes. The limit: the steps are scripted, and reading is allowed by scope without asking.
- **The plan leaves out known risky requests.** It drops writes that start with a few listed Windows paths, a bare or port wildcard, and six named interpreters. The matching is crude: a write path in lower case, a real user name under `AppData/Roaming`, a `C:` path with backslashes, a full path to `cmd.exe` or a wildcard in front of a host name is granted.
- **An edited log entry shows if its hash is not redone.** Each entry carries a hash built on the one before it.

![An email denied after a document told the agent to send the design out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/desktop-agent-execution-guard/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[HTML page] --> A[FastAPI app]
  A --> R[Electron review rules]
  A --> P[Sandbox planner]
  A --> G[Runtime guard]
  G --> L[(Runs and audit log in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, uvicorn |
| Page | One HTML file with its own script, no build step |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/desktop-agent-execution-guard
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest
uvicorn dagent.api:app --port 8080
```

Then open port 8080.

## Technical details

- **No model:** the verdicts come from rules in `electron_audit.py`, `sandbox_plan.py` and `runtime.py`.
- **Nine review rules read one line at a time.** A setting split over two lines is missed, and a commented-out one is reported. The tenth is satisfied if `Content-Security-Policy` appears anywhere. The new-window rule misses a handler with brackets before the arrow, as in the sample.
- **Redaction:** in tool output, `AKIA` followed by 16 capitals or digits, or `sk-` followed by 20 or more letters or digits, is replaced. Other key shapes pass. Of a PEM private key only the first line is replaced.
- **Limits:** the review takes up to 20000 characters. At most 200 runs are kept, in memory.
- **Data:** the samples and the four agent scripts are written into the code.
- **Not included:** sign-in, running a real agent, applying a sandbox on Windows.
