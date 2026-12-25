# Meeting decisions and to-dos from a transcript

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://meeting-context-api.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

After a meeting, people disagree about what was decided and who promised what. This app
reads the transcript and lists decisions and action items, each with the line it came from.
Speaker names can be hidden before anything is stored.

**Live demo: [meeting-context-api.demo.tanglement.ai](https://meeting-context-api.demo.tanglement.ai)**

The sample conversations are invented.

![Decisions and action items beside the source transcript](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/meeting-context-api/docs/main.webp)

## Try it

1. The **Hardware stand-up** sample is loaded. Press **Extract**. You get the decisions, and the action items with owner and due day.
2. Press a button such as "line 6". The sentence behind that item is highlighted in the transcript.
3. Press **Pilot customer call**, tick **redact speaker names**, then **Extract**. The stored transcript shows Speaker A, [email] and [phone] instead of the real values.
4. Press **Brainstorm with no decision**, then **Extract**. It says no decision was made in this conversation.
5. Press **Run the eval**. A table shows what the rules find, miss and get wrong.

## What it does

| Part | What it does |
|---|---|
| Send a transcript | A sample, typed text or a .txt file, one turn per line |
| Decisions and action items | Lists both with their lines, and lets you tick a task as done |
| Source transcript, as stored | Shows the numbered lines after any redaction |
| The same call over HTTP | Shows example `curl` commands |
| Run the eval | Scores the rules on labelled transcripts |
| Telemetry | Shows the server's own figures |

The page shows the rules result first. If the model box is ticked, a second pass can add items from a model.

## How the AI is kept honest

- **Each item cites a transcript line.** The rules build items from a line. A model item is dropped if its line number is outside the transcript, or if too little of its wording matches that line.
- **Some suggestions are filtered out.** A line ending in a question mark, or containing "maybe", is not counted as a decision. Some suggestions still are, such as "Just a thought, let's go with blue".
- **The model adds to the rules list.** It does not remove or reword a rules item. Its word check is loose: it can miss a lost "not", or accept a task that rests on a question.
- **Redaction runs before storage and the model call.** It tries to replace speaker names, other first names from a fixed list, email addresses and some North American phone formats. It misses some, for example a one-letter name or an unusual email address.

![A call with speaker names redacted](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/meeting-context-api/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page or HTTP client] --> A[FastAPI app]
  A --> R[Redaction, if asked]
  R --> P[Pattern rules]
  R -->|optional| G[Model gateway]
  G --> V[Line and word check]
  P --> S[(SQLite)]
  V --> S
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Data | SQLite, in memory unless `DB_PATH` is set |
| Page | One HTML file with its own script, no build step |
| AI | An optional gateway with a `/v1/chat/completions` route, set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and a shell. A model is optional.

```bash
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve   # http://127.0.0.1:8153
```

## Technical details

| Endpoint | Does |
|---|---|
| `POST /v1/transcripts` | Parse, redact if asked, extract and store |
| `GET /v1/transcripts/{id}` | Stored lines, decisions and action items |
| `GET /v1/action-items` | Up to 200 action items, filtered by owner or status |
| `PATCH /v1/action-items/{id}` | Mark open or done |
| `GET /api/metrics` | Counts, delays, sources and rejected model items |
| `GET /docs` | Interactive API reference |

- **Access:** the `/v1` routes need an `x-workspace-key` header of 16 to 128 characters. The store keeps its hash, and another key does not see your records. There are no user accounts.
- **Same upload twice:** a later upload of the same lines with the same options returns the record, while it is still stored. That reply leaves out open questions and rejected items.
- **Privacy:** the gateway receives the transcript lines, after redaction if asked, and a visitor address taken from the request without checks.
- **Limits:** 12,000 characters and 300 transcript lines per upload, blank lines not counted. The model reads the first 60 lines. The store keeps the latest 300 transcripts.
- **Eval:** the core set was written alongside the rules, and tests require 0.9 precision and recall on it. A small hard set of indirect phrasing is not part of that bar, and the rules find none of its items.
- **Language:** the patterns are English only.
- **Errors:** a gateway reply of an unexpected shape can cause an error.
