# Deciding which changes by coding agents can merge unreviewed

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-change-landing-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When software agents write many changes, a team cannot review each one by hand.
This app sorts each change into one of four lanes: land at once, merge queue, a person reviews it, or blocked.
It shows the checks behind each decision.

**Live demo: [agent-change-landing-gate.demo.tanglement.ai](https://agent-change-landing-gate.demo.tanglement.ai)**

The code repository, the agents and the advisory ids are invented.

![The queue of changes sorted into lanes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-change-landing-gate/docs/main.webp)

## Try it

1. Press **1. Run the whole queue**. Two changes land, four join the merge queue, one needs a person and five are blocked.
2. Press **2. A build that is not reproducible**. The two digests differ and the page names the file and line.
3. Press **4. Tamper with the SBOM**. One component version is changed after signing and the check rejects it.
4. Press **5. Auth change goes to a person**. The change sits in code owned by the security team, so a person reviews it.
5. Press **7. Evaluation**. It scores 43 labelled changes and reports 0 unsafe changes landed without a person.

## What it does

| Part | What it does |
|---|---|
| Change queue | Twelve sample changes from four agents, run one at a time or together |
| Change detail | Difference, risk items, affected programs, two builds, part changes, signature and review note |
| Review note | Written from rules, or by a model on request |
| Evaluation | Labelled changes scored by lane, beside a count for a plain size rule |
| Pipeline health | A simulated month with and without the gate, with two sliders |

## How the AI is kept honest

- **Code picks the lane.** A failed hard check blocks, protected folders and agents outside their area go to a person, and the rest is scored. The model writes only the note. The limit: the checks are a short list of patterns and paths.
- **A model note is checked before it is used.** It is rejected, for example, when it names no changed file or uses the word merge or approve. The limit: this is simple text matching and meaning is not checked, so a wrong note can pass.
- **Landing at once needs no changed digest among the programs that remain.** The agent also needs a track record and a low risk score. The limit: removing a program does not count as a change, and an edit after `//` inside a quoted address can look unchanged.
- **Each program is built twice in two settings.** Different digests block the change. The limit: the build is a model in code that hashes selected inputs and knows a few sources of difference. No compiler runs.
- **The signature covers the digest and the parts list.** Changing a part afterwards fails the check. The limit: the demo signs with a shared key whose default is written in the code.

![Two builds of one change giving different digests](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-change-landing-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  C[Sample change] --> I[Import graph] --> B[Two modelled builds] --> S[Parts list and advisories] --> P[Policy and risk score]
  P -->|not blocked| A[Signed statement]
  P --> N[Review note]
  N -->|on request| M[Model gateway] --> V[Note checks]
  P --> U[Browser page]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file with its own script |
| Model | Optional, through a chat completions gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from the project folder, then open http://localhost:8080.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn landing_gate.api:app --port 8080
```

## Technical details

- **Hard checks:** they look for builds that differ, advisory versions and denied licences that newly appear in rebuilt programs, credential shaped strings on added lines, and fewer test functions. They read the files as text, so unusual layouts can slip through.
- **Risk score:** it rises with changed programs, larger differences, some owned paths, risky patterns, files outside the agent's area and an agent without a record. Above 45, a change that passed the hard checks goes to a person.
- **Evaluation:** the expected lanes were written by hand next to the rules, so it guards against regressions and does not measure unseen changes.
- **Pipeline health:** a seeded simulation on invented history, not measured data.
- **Privacy:** there is no sign-in or text box. A model note request sends file names, the number of rebuilt programs, the score, any findings, the start of the difference and a visitor address to the gateway.
- **Not included:** a real repository connection, a compiler, a real signing service or stored history.
