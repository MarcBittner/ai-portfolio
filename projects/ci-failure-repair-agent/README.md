# CI Failure Repair Agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ci-failure-repair-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When a build goes red, someone has to work out whether the new change caused it. This app gathers
evidence, names the cause, proposes a fix for a real regression, and asks a person before the
simulated merge.

**Live demo: [ci-failure-repair-agent.demo.tanglement.ai](https://ci-failure-repair-agent.demo.tanglement.ai)**

The app, repositories, code and build logs are invented.

![A verdict with evidence and a proposed repair](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ci-failure-repair-agent/docs/main.webp)

## Try it

1. Keep **Backend: sleep efficiency tests red** selected and press **Triage and repair**. The evidence shows it fails on this commit and passes on main. Press **Approve**.
2. Pick **Backend: research export privacy test red** and run it. The change leaks personal fields. Press **Approve**, then press it again: the name box has moved to a second person.
3. Under step 3 of the page, press a **Planted fix** button. It is blocked, and the failed check is marked.
4. Pick **Mobile: sync test red, passed on retry**, then **Mobile: build died before any test**, then **Web: red on this branch and on main**, running each. None gets a code change.
5. Read the Evaluation, Pipeline health and Evidence log tables.

## What it does

| Part | What it does |
|---|---|
| Pick a failed CI job | Choose a sample job and see its log, commit and rule |
| Verdict | Shows the cause, the evidence, each attempted fix with its checks, and the diff to approve |
| Try to get a bad fix past the gate | Runs a deliberately bad fix through the same checks |
| Evaluation | Scores triage and the checks on labelled cases |
| Pipeline health | Counts and a median from the runs held in memory |
| Evidence log | Recent actions, each with a hash |

## How the AI is kept honest

- **Triage comes before repair.** Only a job judged a regression gets a fix attempt. The judgement uses log patterns, recorded retries and test runs. The limit: a flaky test with no recorded passing retry, failing in the sandbox and passing on main, looks like a regression.
- **A fix has to pass fixed checks.** The code must be safe to run, pass the failing tests, and pass tests the model was not shown. The limit: the fix and the tests share one Python namespace, and the checks are as good as the hidden tests.
- **Proposed code runs behind limits.** A filter refuses imports, classes, `while` loops and several names. The code then runs in a separate process with trimmed built-ins and a time limit. The limit: this is not a virtual machine.
- **Riskier code needs two names.** A sensitive job needs two different names before its status reads merged. The limit: there is no login, so one person can type both.
- **Completed runs and approvals go into a hash-chained log.** The server checks the chain, and the page shows its answer. The limit: the hashes use no key, the log lives in memory, and it keeps the last 500 entries.

![A planted bad fix blocked by a hidden test](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ci-failure-repair-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> T[Triage rules]
  T --> S[Sandbox process]
  T -->|regression| F[Fix proposal]
  F -.-> M[Optional model gateway]
  F --> G[Checks]
  G --> S
  G --> L[Approval and evidence log]
  T -->|other causes| L
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11+, FastAPI, Pydantic, uvicorn |
| Sandbox | A syntax tree filter and a Python subprocess with resource limits |
| Page | One static HTML file |
| AI | Optional chat completions gateway, called with the standard library |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/ci-failure-repair-agent
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn cirepair.api:app --port 8080   # open http://127.0.0.1:8080
```

Set `LLM_GATEWAY_URL` to a gateway with a `/v1/chat/completions` route to let a model write fixes. The app sends no API key and no model name.

## Technical details

- **Where fixes come from:** each attempt is labelled. Without a gateway, or when a model's fix fails a check, a repair written in advance is shown and labelled as such. A malformed gateway reply can fail the run instead.
- **Privacy:** with a gateway set and the model box ticked, a fix attempt sends it the sample code, tests, log, job rule, a fixed instruction and the address the request reports for the visitor. Visitors cannot submit their own code.
- **Sample jobs:** six, covering three regressions, a flaky test, a full disk and a failure already on main.
- **Storage:** runs and the log are held in memory, up to 200 runs.
- **Evaluation:** the cases were written alongside the rules, so they catch regressions and say nothing about unseen failures.
- **Not included:** no real build system or repository is connected, and merging is simulated.
