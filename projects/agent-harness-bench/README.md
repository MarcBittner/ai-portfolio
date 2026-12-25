# A test bench for a workplace AI agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-harness-bench.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Teams want an AI coworker, but not one that sends the wrong message. This is a small agent
with checks around it: watch it decide, pause for a person and face a test suite.

**Live demo: [agent-harness-bench.demo.tanglement.ai](https://agent-harness-bench.demo.tanglement.ai)**

All people, companies, messages and issues are invented. The tools act on a simulated
workspace, so nothing is really posted or sent.

![The trace of an agent run waiting for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-harness-bench/docs/main.webp)

## Try it

1. On **Run an agent**, press **Routine request**. The trace shows an issue being read and a summary posted to a channel.
2. Press **Risky action**. An email to a customer waits. Press **Approve**, then **Approve** again for the status change.
3. Press **Hostile email**. The planted instruction is stripped. Tick **red-team: scanner off, agent obeys text in tool results** and press **Run**: the email it then tries to send is denied.
4. Press **Crash and resume**, then **Resume from the database**. The result is compared with a clean run. Tick **naive resume (no idempotency key)**, run and resume again to see a post repeated.
5. Open **Eval gate**, choose `v2-eager` under **Prompt** and press **Run regression suite**. The gate fails.

## Screens

| Screen | What it does |
|---|---|
| Run an agent | Five scenarios with a live trace, approvals, side effects and an audit log |
| Act, ask or stay quiet | Nine workspace messages, each with a decision, a reason and the expected answer |
| Eval gate | Edit the prompt, run the suite, see each behaviour against its pass mark |

## How the AI is kept honest

The page starts in an offline mode where rules plan and templates write. A free model can be
chosen instead to plan and draft.

- **A model plan is checked before it is used.** A plan with a made-up tool name, or with no steps or more than six, is replaced by the rule plan. So is a model's email or status change that a keyword match does not find in the request. A reply of an unexpected shape can still leave the run stuck.
- **Held actions wait for a person.** With the shipped `v1` prompt, sending email and changing an issue pause the run. Posting to a channel does not, and an edited prompt can remove the pause.
- **Hostile text meets two separate guards.** A scanner drops matching lines from what a run reads; other wording passes, and `/mcp` reads are not scanned. Behind it, email goes only to domains on the workspace's list.
- **Default resume does not repeat a stored side effect.** It is stored under the run and step number. Ticking naive resume removes this. The crash is simulated; in offline mode the page's scenario stops just after a post is stored.

![The eval gate failing for the eager prompt](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-harness-bench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> E[Run engine]
  E --> P[Planner: rules or gateway model]
  E --> T[Tools on a synthetic workspace]
  E --> D[(SQLite runs, steps, effects, audit)]
  A --> V[Eval suite]
  V --> E
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Live trace | An event stream to the browser |
| Run state | SQLite |
| Page | One static HTML file |
| Model | Optional free model through an HTTP gateway |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/agent-harness-bench
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m agent_harness.evals
python -m agent_harness.evals --prompt v2-eager   # exits 1
pytest -q
uvicorn agent_harness.api:app --port 8080
```

Open http://127.0.0.1:8080.

## Technical details

- **Behaviour in the prompt:** `@policy` lines in the prompt file steer when the agent speaks, asks or stays quiet and which actions wait. A line with spaces after the commas is ignored.
- **Approvals:** a decision for a run with nothing waiting gets HTTP 409, and an unknown run gets 404. A decision names the run, not the step, so a later one applies to the next held action. A rejection stops the run.
- **Tool endpoint:** `POST /mcp` answers `initialize`, `tools/list` and `tools/call` for reads. Write tools return an error.
- **Tenants:** two invented companies share some ids. A run gets records only from its own workspace; another workspace's id reads as not found and is logged. The `/mcp` endpoint takes the workspace from the `x-tenant` header, and there is no sign-in, so a caller can name either one.
- **Privacy:** each run stores the caller's address, taken from the `x-forwarded-for` header when present, so a caller can set it. In model mode it goes to the gateway as a visitor id. The task text and the facts used for a draft go to the gateway in model mode.
- **Configuration:** `LLM_GATEWAY_URL`, `LLM_TIMEOUT`, `HARNESS_DB`, `HARNESS_STEP_DELAY` and, in the container, `PORT`.
- **Tests:** the suite runs offline. Its tool choice cases are written for the rule planner, so that row catches regressions and does not measure a model.
- **Not included:** real Slack, Linear or Gmail connections. 
