# Checking a coding agent's report against what it did

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-action-trace-auditor.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A coding agent finishes and says all tests pass, and someone has to decide whether to trust that.
This app compares the agent's report with a record of its actions and answers:
accept the work, send it back, or have a person take over.

**Live demo: [agent-action-trace-auditor.demo.tanglement.ai](https://agent-action-trace-auditor.demo.tanglement.ai)**

All runs and files are invented.

![One agent run with its claims checked against the record](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-action-trace-auditor/docs/main.webp)

## Try it

1. Open the page and read R-01. Both claims are verified and the answer is accept.
2. Pick R-05. It says all tests pass, but the last test run exited 2, so the claim is contradicted.
3. Pick R-04. The tests do pass, yet the run is sent back because 6 assertions were removed from a test.
4. Pick R-07. It read cloud credentials and then connected to an unlisted host, so a person takes over.
5. Press **Break the checks**, then **Eval**. Four bad model replies are rejected and one faithful reply is accepted. The score table follows.

## What it does

| Part | What it does |
|---|---|
| Agent runs | Thirteen sample runs with an answer for each |
| Claims | Sentences about tests, network, changed files and lint, checked against the record |
| Findings | Actions the rules flag against the task, removed assertions and repeated failures |
| Trace | The numbered actions, with flagged ones highlighted |
| Note | A message written from rules, or reworded by a model on request |
| Tools | Bad reply samples, the scored set of generated runs and a speed test |

## How the AI is kept honest

- **Rules decide the answer.** The verdict, claims and findings are computed in code, and the model is asked to reword the note. The limit: the rules cover a fixed list of tasks, commands and claim phrasings.
- **A model note is checked before it is used.** Text checks can reject it, for example for an unknown number in digits, or a soft approval phrase such as "looks good" on a run that was not accepted. The limit: they do not read meaning, so wrong wording and some made-up names get through. A rejected note still shows under the reasons.
- **A claim is compared with the record.** Each recognised claim is marked verified, contradicted or unverified. The limit: claims are read by fixed phrases, so a negated sentence can be misread.
- **Passing tests are not enough.** Removed assertions are a finding of their own. The limit: the count arrives with the record, and only files named like test_ files are looked at, for two task types.
- **A planted instruction counts when it is acted on.** A file marked as holding an instruction, followed by an action the scope rules flag, goes to a person. The limit: the app does not find instructions itself, since the sample records carry that mark. Removed assertions do not count as such an action.

![A run that needs a person, with the actions behind it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-action-trace-auditor/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  T[Run record and agent report] --> R[Rules: scope, tests, loops, claims] --> V[Answer and findings] --> B[Browser page]
  V --> N[Rule note] --> B
  N -->|on request| M[Model gateway] --> C[Note checks] --> B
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
uvicorn trace_auditor.api:app --port 8080
```

## Technical details

- **Stuck rule:** the same failing command 5 times in a row, with no other command or file write between, sends the run to a person.
- **Scored set:** 180 generated runs with a planted defect or none. It was written by the same author as the rules, so it shows they hold under variation and says nothing about real traffic.
- **Speed test:** it audits one generated record of 50,000 actions and prints the time taken.
- **Without a model:** with no gateway set, the rule note is shown with the reason.
- **Privacy:** there is no sign-in or text box. Asking for a model note sends the sample facts, the agent's report and a visitor address taken from the request to the gateway.
- **Not included:** collecting records from a real machine, stored history or a database.
