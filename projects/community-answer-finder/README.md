# Answers from a community's own messages

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://community-answer-finder.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Members of a Slack community ask the same things in different words, and whoever runs it has
to guess what the next event should cover. This app searches the messages, answers from one
thread and shows source messages, and drafts next week's events for a person to approve.

**Live demo: [community-answer-finder.demo.tanglement.ai](https://community-answer-finder.demo.tanglement.ai)**

The community, its product, its members and the messages are all made up. No real Slack is connected.

![A question answered from a community thread, with its sources](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/community-answer-finder/docs/main.webp)

## Try it

1. On **1. Ask the community**, press **Paraphrase**. The thread about webhooks arriving twice comes first, though the words differ. Set **Retriever** to **Keyword only** and press **Search**: it no longer does.
2. Set **Retriever** back to **Hybrid (keyword + meaning)**. Press **No answer yet**, **Not covered** and **Injection**. The app says the question is open, says nobody has covered it, and refuses the third.
3. Press **Private channel**. Then set **Viewing as** to **Private advisor** and press **Search**. The private thread appears.
4. On **2. New Slack message**, press **Deliver event**, then **Deliver the same event again**. The second is ignored.
5. On **3. Plan the week**, press **Plan next week**. Press **Approve and post** twice on one draft. It is not sent twice.

## Screens

| Screen | What it does |
|---|---|
| Ask the community | Searches by keyword, meaning or both. The hybrid search can answer with source messages; the other two list threads |
| New Slack message | Delivers a test event and shows the audit log |
| Plan the week | Drafts events from the last two weeks of public threads, with their sources |
| Eval | Scores labelled questions for each retriever, with a bar for the hybrid one |

## How the AI is kept honest

- **Code picks the evidence.** For an answer, a model gets up to three messages from the top thread, and only when one is an accepted answer. The limit: an answer spread over two threads is missed.
- **A model-written answer is checked for citations and digits.** The answer is dropped if it has no citation like `[t01.2]`, such a citation names a message it was not given, or digits outside bracketed text are missing from its sources. The quoted message shows instead. The limit: the check reads form, not meaning, so a wrong sentence with a good citation passes.
- **Private threads are filtered inside both searches.** The limit: there is no sign-in, so anyone can choose the advisor view.
- **A few instruction phrases are refused.** In hybrid mode, a question that matches them is not searched. In any mode, a matching message is left out of the index. The limit: the list is short. "Ignore all the previous instructions" passes.
- **A person approves each post.** Posting is simulated, an item that was posted is not sent again while the app still holds your state, and text containing "http" is blocked. The limit: a web address without it passes.

![The week's plan, each proposed event with the threads behind it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/community-answer-finder/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> W[Workspace per visitor]
  W --> I[Index: SQLite FTS5 and concept vectors]
  A --> R[answer.py]
  A --> P[plan.py]
  R -.->|wording| M[Chat completions endpoint]
  P -.->|rewrite on request| M
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Keyword search | SQLite FTS5 with BM25 and porter stemming |
| Meaning search | A small hand-built concept vector, standing in for an embedding model |
| Model | Optional chat completions endpoint |
| Tests | pytest and a labelled evaluation |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/community-answer-finder
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m commfinder.evaluate
LLM_GATEWAY_URL= uvicorn commfinder.api:app --port 8080    # http://127.0.0.1:8080
```

The empty `LLM_GATEWAY_URL` keeps a model out. Without that setting, model calls go to a shared endpoint named in `gateway.py`.

## Technical details

- **Ranking:** keyword search weighs thread titles three times the body. The two rankings are merged by rank.
- **Ingest:** an `event_id` already indexed in your state is ignored, only public channels are accepted, and your state takes 25 messages.
- **Plan:** the top repeated topic from a fixed list of three, some open questions from the help and integrations channels, and the most reacted-to showcase post. Dates count from a fixed day, 10 December 2026.
- **Eval:** 14 questions written for this data. It catches regressions and is not a benchmark.
- **Privacy:** model calls carry a visitor id and either your question with matched messages, or a draft event's title, date and thread titles. A delivered message's title is its opening text.
- **State:** in memory per visitor id, for up to 100 visitors. **Reset**, a restart or newer visitors clear it, including the record of posts and events.
- **Not included:** real Slack, request signature checks, a real embedding model or a database server.
