# Social post intake with an agent endpoint

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

For a marketing team that wants to know what is being said about a brand today. The service takes
posts in three different shapes, stores them once, and lets a person or an AI agent ask about them.

No live demo runs now. Run it on your own machine with the steps below.

All brands, platforms and posts are invented.

![The main screen](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/social-signal-mcp/docs/main.webp)

## Try it

Start the app as shown under Run it, then open http://localhost:8080.

1. Press **What is happening with Quark Sneakers?**. The agent calls a trend tool, then a post search, and the trace shows each call.
2. Press **What is happening with Lumen Bikes today?**. No spike is flagged.
3. Press **Replay burst**. On the first press, of 30 records, 24 are new, 2 are repeats and 4 are rejected, with reasons.
4. Ask the Lumen Bikes question again. A volume spike is flagged, with post ids.
5. Press **Off-topic: the weather**. No tool is called. **Reset data** removes the burst.

## What it does

| Part | What happens |
|---|---|
| Ask the agent | Plain code picks and calls the tools for a question |
| Replay a live feed burst | Sends new, repeated and broken records through intake |
| Eval | Checks the planner, the spike rule and the answer check without a model |
| Connect your own agent | Shows the command that adds the `/mcp` endpoint to an agent |

## How the AI is kept honest

- **Code picks the tools, not the model.** A keyword planner turns the question into tool calls. A question the planner does not know is turned away or misread.
- **A model answer is checked for numbers and post ids.** A template replaces it for digits absent from the tool facts, a lower-case post id such as [forum:fr77], alone in its brackets, that no tool returned, or over 90 words. Words are not checked, so a false claim can pass.
- **Search results are kept small.** The post search returns at most 10 posts and clips long text to 140 characters.
- **Repeats are stored once.** A post is counted as a duplicate when its platform and id match a stored one, or its platform, author and text do.
- **Some broken records are set aside with a reason.** A missing field, an unreadable time, a time over an hour past the data's clock or text over 1,000 characters after extra spaces are removed rejects a record. The last 50 are kept, with their first 120 characters.

![The page after steps of Try it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/social-signal-mcp/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Posts from three platforms] --> N[Normalise and check]
  N --> D[(SQLite in memory)]
  N --> X[Dead letter list]
  B[Browser] --> A[FastAPI app]
  A --> G[Planner]
  G -->|MCP client session| T[MCP tools]
  C[Your agent] -->|/mcp| T
  T --> D
  A -.->|facts| M[Language model gateway]
  M -.-> V[Answer check]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, pydantic, uvicorn |
| Store | SQLite in memory |
| Agent tools | The `mcp` package, over HTTP at `/mcp` or over stdio |
| Page | One static HTML file |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e ".[dev]"
pytest
python -m signalmcp.evalrun
uvicorn signalmcp.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to an OpenAI-style gateway that needs no model name or key. Without it, no model is called.

## Technical details

- **Data:** fourteen days of generated posts about three brands. Sentiment is a small word list.
- **Spikes:** to be flagged, a day needs at least 15 posts, 5 earlier days with posts and a spike score of 3 or more.
- **Tools:** `search_posts`, `topic_trend`, `compare_brands`, `get_post` and `ingest_status`. `python -m signalmcp.server` runs them over stdio.
- **Privacy:** stored posts hold a short hash of the author name. Rejected records can keep the raw name, and recent ones are listed at `/ingest/stats`.
- **Not included:** sign-in, real platform connectors and a lasting database. Any caller can add posts or reset the store.
