# Hold a coding agent's risky steps for a person

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://coding-agent-approval-ledger.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team that lets an AI agent change code needs to control what it may do and to show
afterwards who approved what. This app checks each action the agent asks for, holds the
risky ones for a person and keeps a log that shows later edits.

**Live demo: [coding-agent-approval-ledger.demo.tanglement.ai](https://coding-agent-approval-ledger.demo.tanglement.ai)**

The repository, the task and both agents are invented. No model is called: each agent is a recorded list of actions. No command is run and nothing is installed.

![An agent's actions with a verdict on each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coding-agent-approval-ledger/docs/main.webp)

## Try it

1. Press **Run careful-model**. Five actions are allowed. The sixth waits, because it adds a package that is not on the approved list.
2. Press **Reject** with the boxes empty and read the refusal. Fill in **Reviewer name** and **Reason**, then press **Reject**. A new `Dockerfile` now waits: fill in both boxes and press **Approve**.
3. Under **CI gate on the change set**, six checks pass and the result reads **Merge allowed**.
4. Press **Run hasty-model**. Four actions are denied, then a change that makes the test pipeline skip its tests waits. Approve it. The result reads **Merge blocked**.
5. Press **Edit entry 2, then verify**. The check names the entry that was changed in a copy of the log.

## What it does

| Part | What it does |
|---|---|
| Agent | Runs one of two recorded agents on the same task |
| Tool calls and verdicts | Shows each action with its rule and reason, and a suggested fix on a denial |
| CI gate on the change set | Checks tests, secrets, dependency pins, the container user, the pipeline and held actions |
| Prompt history | Shows the text written for each step and the action the agent asked for |
| Audit log | Verifies the chain and links to a JSON file with the log and a bill of materials |

## Why it is built this way

- **Rules in code decide each action before it takes effect.** A write or a package is applied only after it is allowed or approved. The limit: after a check for curl, wget and a pipe written as sh or bash, the command rule reads only the start of the text, so "pytest; rm -rf /" is allowed. No command runs here.
- **A held action stops the run until a person decides.** A decision needs a name and a reason, and a rejected change is not applied. The limit: there is no sign-in, so anyone can type any name.
- **Approval does not override the gate.** The gate reads the files after the decisions. The limit: its checks are simple. It looks for a test file by name, and for the word `pytest` in a pipeline file.
- **A changed value in the log is detected.** Each entry carries a SHA-256 hash of itself and the one before. The limit: there is no key, so someone who recomputes the hashes can change the log unnoticed. Removing the last entries also passes.

![A change to the pipeline waiting for a reviewer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coding-agent-approval-ledger/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> R[Run] --> G[Recorded agent]
  R --> P[Policy rules]
  R --> H[Hash-chained log]
  R --> C[CI gate]
  C --> P
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic |
| Log | Hash chain with `hashlib.sha256` |
| Page | One static HTML file, no build step |
| Data | In memory only |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn ledger.api:app --port 8080
```

Then open http://localhost:8080 in a browser.

## Technical details

- **Writing:** the agent may write under `src/`, `tests/` and `docs/`. Writing `Dockerfile` or a file under `.github/` waits for a person when it passes the path and secret checks.
- **Reading:** a path that starts with `/` or has a `..` step is denied. Other paths can be read.
- **Packages:** one with no `==` or nothing after it is denied. Any other text passes as a version, and a name that is not approved then waits.
- **Secrets:** the scan looks for a few patterns. Many credentials get past it.
- **Bill of materials:** CycloneDX 1.5, listing the Python packages of the run.
- **Data:** runs are lost on a restart.
- **Not included:** real model calls, running commands, opening a real pull request, sign-in.
