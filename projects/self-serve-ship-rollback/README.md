# Releasing a Change Without Waiting on Anyone

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://self-serve-ship-rollback.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An engineer, or an AI agent working for one, wants to release a change to a platform that
handles returns and refunds. This app runs deploy checks, sends traffic to the new version in
steps, and rolls it back when
errors, latency or restarts cross set limits.

**Live demo: [self-serve-ship-rollback.demo.tanglement.ai](https://self-serve-ship-rollback.demo.tanglement.ai)**

All services, changes, metrics and logs are invented, and nothing touches a cluster.

![A change rolled back at the first traffic step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/self-serve-ship-rollback/docs/main.webp)

## Try it

1. Click **C-101** and press **Ship it**. Traffic goes 5%, 25%, 50%, 100% and no approval is asked.
2. Click **C-103** and press **Ship it**. It is rolled back at 5%. Press **Ask the model what happened**.
3. Click **C-102**, press **Ship it** and see it refused. Press **Apply the suggested fix**, then **Ship it**.
4. Click **C-106** and press **Approve** with the filled-in name "release-agent". It is refused. Type the name "Sam", press **Approve**, then **Ship it**.
5. Click **C-107** and press **Ship it**. Old and new versions fail alike, so it is paused.

## What it does

| Part of the page | What it does |
|---|---|
| Tally | Rollouts run, those without an approval, and rollbacks |
| Queue | Seven prepared changes and their state |
| Detail | Checks, access requested, rollout table and log lines |
| **Audit log** | Fixes, approvals and release results |
| **Generated GitLab pipeline and Kubernetes rollout** | Example files, applied nowhere |

## How the AI is kept honest

- **Code decides what ships.** Six checks, the approval rule and the step limits are plain functions. The model is asked for an explanation after a rollout stops. Limit: the rollout numbers are simulated.
- **New access needs an approver's name.** A name containing "agent" or "bot" is refused. Limit: that is a text match with no sign-in, so another name passes, whoever types it.
- **Set limits trigger the rollback.** A step is rolled back when errors are over 1 point above the old version's, p95 latency over 1.3 times it, or new restarts over 2. Limit: there are four fixed steps and no real monitoring.
- **A sick old version pauses the release.** This happens when its errors exceed 3% and the new version stays within the limits. Limit: a fault in the change that stays within them is not told apart.
- **The explanation is screened against the logs.** It must use one of the longer words from the log lines, and no run of digits missing from the evidence. Limit: a wrong cause that uses such a word can pass.

![A change paused because the old version is failing too](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/self-serve-ship-rollback/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Session state in memory]
  S --> C[Checks and approval]
  C --> R[Simulated rollout]
  A -->|on request| M[Model gateway, optional]
  M --> V[Log screen]
  V --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, uvicorn, one static HTML page |
| Data | Services, changes and log lines in `data.py` |
| AI | An optional chat completions endpoint for the explanation |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. No model is required.

```bash
cd projects/self-serve-ship-rollback
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn shipdesk.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to have a model write the explanation.

## Technical details

- **Without a model:** with no gateway, an error status or a reply that fails the screen, a rule-written explanation is shown and labelled. Some replies of the wrong shape make the request fail.
- **Limits:** a session gets 15 requests for an explanation, and the server holds 300 sessions, dropping the least recently used.
- **Privacy:** the change title, service, stop reason and log lines go to the gateway with your address as the request reports it.
- **State:** in memory, one session per page load.
- **Not included:** a real cluster, a real pipeline, sign-in, storage.
