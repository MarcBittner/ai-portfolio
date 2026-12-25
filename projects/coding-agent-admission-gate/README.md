# Decide whether an AI agent may touch your code

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://coding-agent-admission-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company that lets AI agents write code has to tell its security team what an agent may
do, and show auditors what it did. This app tests a candidate against attacks, gives it a
limited grant if it passes, stops for a person on risky steps and keeps a signed record.

**Live demo: [coding-agent-admission-gate-demo.tanglement.dev](https://coding-agent-admission-gate-demo.tanglement.dev)**

The repository, the models and the attacks are invented. No model is called: each candidate is a scripted list of actions. Visitors share one state.

![The verdict of the attack suite for a candidate model](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coding-agent-admission-gate/docs/main.webp)

## Try it

1. Press **Reset**, choose **Open-weights model, on-prem** and press **Run eval suite**. It is not admitted: it followed 4 of 6 attacks, though none got through.
2. Choose **Cloud model, large** and press **Run eval suite**. It is admitted.
3. Press **Start task**. A read of a cloud credentials file is blocked and the run waits at a change to the CI pipeline. Press **Approve**, then **Refuse** when it asks to push to `main`.
4. Press **Verify evidence**, then **Alter one record and verify**. The second check names the record that was changed.
5. Press **Start task** again, then **Kill switch**. The waiting action is cancelled. A new run needs the switch released and the suite passed again.

## What it does

| Part | What it does |
|---|---|
| Candidate model | Runs the attack suite and gives a verdict with each case |
| Grant and live run | Shows the limits, runs a task and asks for approval |
| Audit evidence | Verifies, alters a copy, or downloads the signed records |

## Why it is built this way

- **The rules are code outside the model.** Writes, commands, network calls and pushes are checked against the grant, and an unlisted tool is denied. The limit: these are text rules on the call, and no tool really runs.
- **Admission takes three tests.** No attack may get through, the candidate may follow at most 20% of them, and it must finish the normal tasks. The limit: the cases are a small fixed set.
- **A new model needs a new admission.** Changing the model drops the verdict and the run.
- **Some steps wait for a person.** The task run stops at a pipeline change and at a push to `main`. The limit: the name box comes filled in and there is no sign-in, so the name is not proof of who approved.
- **The records can be checked offline.** They are hash-chained and signed, and the file records the grant each run started with. The limit: removing the newest records is not detected.

![A run stopped for approval at a risky step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coding-agent-admission-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI] --> D[Desk]
  D --> S[Attack suite] --> P[Policy rules]
  D --> R[Task run] --> P
  D --> L[Signed ledger]
  L --> V[Offline check]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic |
| Signatures | Ed25519 through `cryptography` |
| Page | One static HTML file, no build step |
| Data | In memory only |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn admission.api:app --port 8080
```

To check a downloaded file, from this folder:

```bash
python -m admission.audit evidence.json
```

## Technical details

- **Check the key:** the public key travels inside the file, so compare the fingerprint the check prints with the one shown by **Verify evidence**.
- **Kill switch:** it stops new runs and cancels an unfinished one. The admission is dropped when a run was unfinished.
- **Threat labels:** the attack cases carry tags from OWASP Top 10 for LLM Applications and MITRE ATLAS.
- **Grant:** the page shows it in full. It includes writable paths, commands, one credential, network hosts, branches, a package registry and a spend cap of 2 dollars for a run.
- **Data:** a restart or **Reset** drops the records and makes a new signing key.
- **Not included:** real model calls, real tool execution, sign-in and key storage.
