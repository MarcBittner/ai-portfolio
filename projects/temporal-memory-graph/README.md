# temporal-memory-graph

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://temporal-memory-graph-demo.tanglement.dev

![the memory graph answering where the user's sister lives, beside the outdated note vector search returns](docs/screenshot.png)

A personal assistant that remembers your work and family has a problem: facts change. Someone moves, gets a new job title, hands a project to a colleague. Searching old messages for similar words often brings back the version that is no longer true. This demo turns short notes into linked, dated facts, answers from them, and shows every step it took to get there. All people, companies and notes are invented.

## Try it

1. Press **Reset sample data**, then **Where does my sister live?** The answer is Denver. The box **What plain vector search returns first** shows the older Boston note, marked **Out of date**.
2. Press **What is the job title of the person who owns the Q4 roadmap?** The answer follows two links: the roadmap's owner, then her title, each with the note it came from.
3. Type `Who owns the Q4 roadmap?` in **Question**, set **True on** to 10/15/2026 and **Using notes up to** to 11/01/2026, and press **Ask**: Marco. Set **Using notes up to** to 12/15/2026 and press **Ask** again: Priya, because a correction recorded in November changed what was true in October.
4. Set **True on** back to 12/15/2026 and press **Where does Marco live?** It says **I do not know**, and the step table marks `walk_graph` as the step that stopped, with the reason.
5. Leave the note `Anna moved to Seattle.` and press **Add note**. You see a new fact, and the Denver fact closed rather than deleted. Ask step 1 again and the answer is Seattle.

## Why it is built this way

- Facts are only ever added. When a fact ends is worked out when it is read, so a late correction needs no rewriting, and the memory can answer both "what was true then" and "what did we know then".
- Relationships say whether they replace or accumulate. A person has one home but can work on several projects, and the query treats each correctly.
- Text search and graph walking do different jobs. The graph picks the answer. Keyword and vector search find the notes around it, and notes used as evidence are ranked first.
- A language model may suggest extra facts from a new note, but code keeps one only if the relationship is known and both names are written in the note. The answer itself is never written by a model.

## Technical details

- Python 3.11, FastAPI (`/docs` lists the endpoints), PostgreSQL 15 through psycopg with parameterised SQL.
- Storage: notes, entities, aliases such as "my sister", and an append-only table of assertions. A window function (`lead`) turns assertions into validity intervals, filtered first by the date the note was recorded.
- Retrieval: a BM25 inverted index, sparse hashed character-trigram vectors, reciprocal rank fusion, then a re-rank that puts graph evidence first.
- The planner is a fixed set of patterns that chooses which relationships to follow. Each tool call records its input, output, success and time.
- One plain HTML page. One Docker image that starts its own PostgreSQL, or uses `DATABASE_URL` when set. Visitors share the data.
- Tests: pytest against a real PostgreSQL, run in CI. They cover extraction, dates, two-link questions, late corrections, failures, replayed notes and a model that is not there.
- Not included: a neural embedding model, free-form questions beyond the listed relationships, extraction of arbitrary sentences without the model, sign-in, per-user memories. The indexes are rebuilt per question, which suits a few hundred notes and no more.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, only the built-in rules extract facts.

```sh
docker build -t temporal-memory-graph . && docker run -p 8080:8080 temporal-memory-graph
```
