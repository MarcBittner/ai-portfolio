# Which of your form rules will an AI agent skip?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-write-preflight-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A company that lets an AI agent write to its ServiceNow system can lose rules without seeing it,
because many live on the form people fill in. This tool reads the exported rules and
the agent's tool list, shows what each tool skips and sets off, and writes the repair files.

**Live demo: [agent-write-preflight-demo.tanglement.dev](https://agent-write-preflight-demo.tanglement.dev)**

The sample company and its records are invented.

![The report on the six sample tools](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-write-preflight/docs/main.webp)

## Try it

1. Press **Check the sample agent**. A table shows six tools, and the line above it says that 2 of 6 can do something your people are not allowed to do on the form.
2. Press **resolve_incident** in the table and compare **A person on the form** with **The agent through the API**. Press **Let the agent do it**. Under **Predicted and happened**, 14 records change and 14 e-mails go out.
3. Press **Put the gate in front**, then **Let the agent do it**. The gate asks a person to decide. Press **Link one more ticket**, then **Approve**. The approval is refused as made for 14 tickets, now 15. Press **Approve** again.
4. Press **update_server_record**. A script is missing from the export, so the verdict is "do not connect". Press **Show the script**, **Use this script** and **Check again**. It becomes "needs a gate".
5. Press **Use your own export**, download the two sample files, choose them and press **Check my files**.

## What it does

The main parts of the page are these.

- **Report:** one row per tool with rules skipped, side effects, what could not be read, and a verdict.
- **Sandbox:** runs the agent with or without the gate and compares the prediction with what happened.
- **Repair files:** stricter tools, a gate file, data policies and the whole report.
- **Your own export:** the same check on your files. A **3-minute tour** button leads through the page.

## Why it is built this way

- **A missing script is reported.** In the sample, a rule calls a script include that the export lacks, and that tool is rated "do not connect" until you add it. The limit: it cannot list a rule that was never put into the export.
- **The prediction is compared with a run.** One part reads the scripts and another runs them in a small sandbox. The limit: the sandbox is a stand-in written for this project, so agreement with it is not agreement with ServiceNow.
- **An approval holds what the person saw.** It stores the arguments, the record, the list of other records and the people counted. In the sample, linking one more ticket gets the old approval refused. The limit: a change on a real instance between the last check and the write is not caught.
- **Data policies first, the gate second.** The report lists data policies to add, so the server holds more of the form rules. The gate covers how many records one call may touch and when a person must agree. The limit: test the policies on a development instance.

![The sandbox after a run, with predicted and happened effects](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-write-preflight/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  X[Update set XML and tool list] --> R[Rule and script reader]
  R --> P[Report and repair files]
  P --> G[Gate served over MCP]
  A[Agent] --> G
  G --> S[(Sandbox records)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React, TypeScript, Vite |
| App | Python 3.11 or newer, FastAPI, the `mcp` package |
| Scripts | tree-sitter for JavaScript, V8 through mini-racer |
| Data | SQLite in memory |
| Tests | pytest, hypothesis and Vitest |

## Run it

Needs Python 3.11 or newer and Node with npm. Run from this folder.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e .
cd web && npm ci && npm run build && cd ..
python -m preflight   # http://localhost:8080
```

## Technical details

- **Pipeline:** `preflight check` reads an update set and a tool list, and writes the repair files when given `--out`.
- **The agent:** with `ANTHROPIC_API_KEY` set, Claude is tried through the Messages API (default `claude-opus-5-6`, change it with `ANTHROPIC_MODEL`). Without a key, a model behind `LLM_GATEWAY_URL` is tried. With neither, a script acts. It also takes over after some model failures, such as an error reply. The run names who acted.
- **Development instance:** `preflight gate` takes `--instance`. It was tested against the sandbox, not a real instance.
- **What it ignores:** rules that are not in your export, before-query rules and scheduled jobs. Client scripts, and record access rules that decide by script or condition, are listed under "could not read".
- **Privacy and limits:** there is no sign-in, and the page does not connect to an instance. Uploads are read in memory and not kept, with 5 MB for the update set. A restart ends approvals.
- **Tests:** `pip install -e ".[dev]"`, then `pytest`.
- **Not included:** the sample update set was written by hand, not exported from an instance. This project is not made or endorsed by the owners of ServiceNow or Claude.
