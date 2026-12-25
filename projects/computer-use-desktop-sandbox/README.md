# A practice desktop for computer-using AI agents

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://computer-use-desktop-sandbox.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

An AI agent that clicks and types in business software breaks when a button moves or gets a new
name. This app is a small simulated desktop where you can watch an agent do a task, change the
screen under it, see it recover, and take the controls yourself.

**Live demo: [computer-use-desktop-sandbox.demo.tanglement.ai](https://computer-use-desktop-sandbox.demo.tanglement.ai)**

The desktop, the app on it and its figures are invented. No real machine is started.

![The simulated screen and the step log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/computer-use-desktop-sandbox/docs/main.webp)

## Try it

1. Press **1. Run a goal from scratch**. The agent signs in, downloads a report and files it from the terminal. The step log lists each action.
2. Press **2. Change the app, replay the recipe**. The export button now sits behind a menu. The recorded click misses, the agent opens the menu and logs the repair.
3. Press **3. Take over mid-run**. The run pauses and a stray agent click is refused. Then press **Resume agent** to let it finish.
4. Set **Screen** to persistent, press **New screen**, **Run**, then **Restart screen** and **Run** again. The second run skips sign-in.
5. In the **Eval** tab, compare four ways of operating the screen on three goals and four app versions.

## What it does

| Part | What it does |
|---|---|
| Screen | A drawn desktop with a ledger app and a terminal, with Run, Step, Take over and Restart |
| Step log | A run's actions, skipped steps and repairs |
| Eval | A table of passes for each way of operating |
| Plan cache | The recipes learned from successful runs in this browser |
| API, SDK, MCP | Examples of driving the screen from code |

## How the AI is kept honest

A language model is optional and may propose the plan. The default is a rule planner.

- **Code checks what a step expects.** Built-in goals give each step an expected result, and a miss the agent cannot repair fails the run. A model's plan may leave the expectation out, and for a goal you word yourself it has no final goal check.
- **A model plan is tried on a scratch screen first.** If it cannot be read as steps or fails there, the rule planner takes over for a goal it recognizes, and otherwise no run starts. It picks among three goals by keywords, so it can do something other than what you typed.
- **A person can take the screen.** While they hold it, input sent as the agent is refused: the REST call gets an HTTP 409 and the MCP tool returns an error. The server trusts the label on each request, so it is not access control.
- **A cached recipe needs no planning call.** On an unchanged layout, the eval's repeat runs of the three goals count no perception calls.

![The screen after a person took over](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/computer-use-desktop-sandbox/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  S[TypeScript SDK] --> A
  C[MCP client] --> A
  A --> R[Agent loop and recipe cache]
  R -->|optional plan| M[Model gateway]
  R --> W[Simulated desktop]
  A --> W
  A --> D[(SQLite: persistent screens)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, served by Uvicorn |
| Page | One plain HTML file with its own script |
| Storage | SQLite for persistent screens |
| Client | TypeScript SDK in `sdk/ts/` |
| Model | A chat completions gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest, and the Node test runner for the SDK |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/computer-use-desktop-sandbox
./run.sh setup
source .venv/bin/activate
./run.sh test
./run.sh eval
./run.sh serve
```

The server listens on port 8030 of this machine by default.

## Technical details

- **Screen:** the agent reads a list of controls with names and positions, not pixels. The picture is drawn for people.
- **Shell:** `ls`, `mkdir`, `mv`, `cp`, `wc`, `cat`, `head` and `pwd`, run against a made-up filesystem. A line that starts with another command is refused.
- **App versions:** `base`, `renamed`, `moved` and `menu`.
- **Eval:** offline and repeatable. Plans with exact names pass 6 of 12 and with healing 12 of 12. Recorded coordinates alone pass 3 of 12 and with repair 12 of 12.
- **Persistence:** a persistent screen keeps files and sign-in across a restart of the screen. It survives a server restart when `DESKTOP_DB` names a file.
- **MCP:** `/mcp` offers screen tools. It has no tool for starting an agent run.
- **Privacy:** there is no sign-in. Anyone holding a screen's id can drive it. When the model is asked, the goal and a forwarded or connecting address go to the gateway.
- **Limits:** the recipe cache is in memory and is lost when the server stops.
