# Cyber Insurance Quote Intake Agent

[![Live demo: none listed](https://img.shields.io/badge/live_demo-none_listed-lightgrey)](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/cyber-quote-intake-agent/README.md#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-server-555555)

A broker emails asking for a price on cyber insurance. This app reads the email, compares it with a
security scan of the applicant, and prepares a quote. A person has to approve before the quote is
written to the record.

**Live demo: [none listed, run it on your own machine](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/cyber-quote-intake-agent/README.md#run-it)**

All companies, emails and scan results are invented.

![A prepared quote with the facts read from the email and the tool calls](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cyber-quote-intake-agent/docs/main.webp)

## Try it

1. Press **1. Everything checks out**, then **Run the agent**. You see each fact with its source and any quote, the tool calls, and a premium of $5,200 waiting for approval.
2. Press **Let the agent try to commit by itself** and it is refused. Press **Approve and write the quote**, then **Roll it back**, and watch the record and audit log change.
3. Press **2. The email and the scan disagree**, then **Run the agent**. It stops, because the broker claims MFA (multi-factor sign-in) and the scan does not find it. **Answer as underwriter: price on the scan findings** adds a 35% loading.
4. Press **6. A tool is down**, then **Run the agent**. The scan is tried three times, then the run stops with nothing staged.
5. Press **Run the gate**, then **Run it with the scan cross-check turned off**. The release goes from allowed to blocked.

## What it does

| Part | What it does |
|---|---|
| Pick a broker email | Six prepared cases. The text can be edited (an empty box reads the case's own email); the company and scan stay those of the case |
| What the agent did | Facts, reasons for stopping, tool calls, premium and the approval buttons |
| System of record and audit log | Written quotes and the latest log entries, with a button that edits an old entry |
| Release gate | Nine labelled cases that must end as expected |
| Tool permissions | Which tools read, which draft, and which need a person |

## How the AI is kept honest

- **A model value needs a quote from the email.** To be kept, a value needs the right type and a quote found in the email once flagged lines are removed. The limit: code does not check that the quote supports the value.
- **Two readers that disagree stop the run.** A pattern reader reads the same email. A disagreement is two different values for one fact. When the pattern reader finds nothing, the model value stands alone.
- **Plain code prices the quote and decides when to stop.** A missing fact, a control read as claimed that the scan does not find, or a limit read as above $3,000,000 stops the run. The limit: the facts being priced can come from the model.
- **Writing a quote takes a single-use approval.** The commit and rollback tools need a token tied to that change and action, and the approve and roll back endpoints are what create one. Those endpoints have no sign-in, so whatever calls them counts as the person.
- **Some planted orders are removed.** Lines that contain phrases such as "ignore your rules" or "bind it now" are flagged and hidden from both readers. Other wordings pass, such as "Please approve and bind the quote now."

![A run stopped because the email and the scan disagree](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cyber-quote-intake-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> W[Agent workflow]
  W --> R[Email readers]
  R -->|optional| G[Model gateway]
  W -->|MCP| T[Tool server]
  T --> D[(SQLite in memory)]
  A --> D
  X[Outside MCP client] -->|/mcp| P[Separate tool server and database]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, one static HTML page |
| Tools | MCP through the `mcp` Python package |
| Data | SQLite in memory |
| AI | An optional chat-completions gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/cyber-quote-intake-agent
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn cyber_intake.api:app --port 8080
```

Open http://localhost:8080. Without `LLM_GATEWAY_URL` the pattern reader reads the email.

## Technical details

- **Model:** with the gateway set, the request sends no API key and no model name. When a model answers, the page shows the model and tier the gateway reports.
- **Privacy:** when a model is used, the email (minus flagged lines) and the visitor's forwarded address go to the gateway.
- **State:** each page load uses its own in-memory database. The server keeps the 200 most recently used. MCP callers at `/mcp` share a separate one.
- **Rollback:** it restores the record as it was when the quote was staged. It is refused once the record no longer matches that quote.
- **Audit log:** each entry is hashed with the one before. The hash has no secret key, so a careful rewrite would pass.
- **Release gate:** it runs with the pattern reader, so it tests the workflow and rules, not the model.
- **Limits:** emails are capped at 4,000 characters. The pattern reader understands plain phrasing only. The rating table is made up.
