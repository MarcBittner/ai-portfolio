# Temporal Memory Graph

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://temporal-memory-graph-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

An assistant that remembers your work and family has a problem: facts change. People move
or hand over a project. This app turns short notes into dated facts,
answers from the ones that were true on the day you ask about, and shows its steps.

**Live demo: [temporal-memory-graph-demo.tanglement.dev](https://temporal-memory-graph-demo.tanglement.dev)**

The people, companies and notes are invented.

![The memory answers with the current city, beside the outdated note that plain search returns](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/temporal-memory-graph/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Where does my sister live?** The answer is Denver. Under **What plain vector search returns first** you see the older Boston note, marked "Out of date".
2. Press **What is the job title of the person who owns the Q4 roadmap?** The answer follows two links, first the owner and then that person's title, each with its note.
3. Type `Who owns the Q4 roadmap?` in **Question**. Set **True on** to 15 October 2026 and **Using notes up to** to 1 November 2026, then press **Ask**: Marco. Move **Using notes up to** to 15 December 2026 and ask again: Priya. A correction written in November changed what was true in October.
4. Set **True on** back to 15 December 2026 and press **Where does Marco live?** It says "I do not know." The steps show `walk_graph` as the place where it stopped, and why.
5. Leave **Anna moved to Seattle.** in the **Note** box and press **Add note**. The Denver fact is closed, not deleted. Ask step 1 again and the answer is Seattle.

## What it does

| Part | What it does |
|---|---|
| Ask the memory | Takes a question, the day you ask about and the last note date to use |
| Memory graph answer | Gives the answer with the linked facts and their notes |
| What plain vector search returns first | Shows the note a similarity search would have picked |
| Why: every step the agent took | Lists each tool with its input, output and time |
| Tell it something new | Adds a note and shows which facts it opened and closed |
| What the memory holds | Lists the facts, with the dates they held |

## How the AI is kept honest

- **The model does not write the answer.** Answers come from facts on the path, put into fixed sentences. A question outside nine kinds of relationship gets "I do not know."
- **A new fact closes the old one without erasing it.** The end date is worked out when the fact is read, from the next fact about the same thing. **Reset sample data** does erase added notes.
- **It can answer from what was known at the time.** Notes dated later than your limit are left out. The app trusts the date typed on a note, so a note with the wrong date is used on the wrong day.
- **A fact suggested by a model is checked first.** The relationship must be on a fixed list, and both names must be in the note. The check does not read meaning. From "Lee met Anna in Seattle", a wrong suggestion that Lee lives in Seattle is kept.

![Two answers to the same question, before and after a late correction](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/temporal-memory-graph/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  N[New note] --> R[Text rules]
  N -->|if ticked| M[Model suggests facts] --> C[Name and relation check]
  R --> D[(PostgreSQL: notes and facts)]
  C --> D
  Q[Question and two dates] --> P[Plan the links to follow]
  D --> W[Walk the dated facts]
  P --> W --> A[Answer with notes]
  D --> S[Keyword and vector search] --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI |
| Data | PostgreSQL through psycopg |
| Search | BM25 and hashed letter triples, written in Python |
| Page | One plain HTML file, no build step |
| AI | An optional chat completions gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest against a real PostgreSQL |

## Run it

Needs Python 3.11 or later and Docker for the database. The tests reset the notes in that database.

```bash
cd projects/temporal-memory-graph
docker run -d --name memory-db -p 5432:5432 -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=app postgres:15
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m memgraph   # http://localhost:8080
```

## Technical details

- **Data:** twenty sample notes. Visitors share the memory, which holds up to 300 notes, and anyone can reset it.
- **Privacy:** a note goes to the model gateway only if you tick **Also ask a small language model**. Then the note and the visitor's network address are sent.
- **Model:** `LLM_GATEWAY_URL` points at a chat completions gateway. The request sends no API key and no model name. 
- **Text rules:** they know common sentence shapes, such as "Anna moved to Denver". "Anna settled in Seattle." is stored and searchable but yields no fact.
- **Search:** it finds the notes shown beside the answer and does not choose the answer. The vectors compare spelling, not meaning. The indexes are rebuilt for each question.
- **Tests:** they cover dates, two-link questions, late corrections, repeated notes and a missing model.
- **Not included:** sign-in, a memory per visitor and a neural embedding model.
