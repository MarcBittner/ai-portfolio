# Same address, which building?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://same-address-which-building.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)
![Claude Haiku 5.5](https://img.shields.io/badge/Claude-Haiku_5.5-D97757)
![Claude Opus 5.6](https://img.shields.io/badge/Claude-Opus_5.6-D97757)

Records write one building's address in several ways. A wrong match can put a neighbor's leaking
tank on a clean building. This app says which records it used, left out or could not settle.

**Live demo: [same-address-which-building.demo.tanglement.ai](https://same-address-which-building.demo.tanglement.ai)**

The county, towns, buildings, owners, listings, cleanup cases and all records are made up.

![The answer for one building, with the records left open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/same-address-which-building/docs/screenshot.png)

## Try it

1. Press **Answer this question**. The tax roll gives 18,400 sq ft, the listing 21,000. An open and a closed case are "next door or here". Records at 410 North are not used.
2. Press **10**. The open case in the "rear yard" moves to **Not used, and why**. Over 40 questions, wrong records used go from 1 to 3, records left open from 28 to 19, and cost per 100 questions from 41.6 to 8.58 cents.
3. Open **How this answer came about** and press **Download this trace (JSON)**.
4. Press **Start over**.

## What it does

| Part | What it does |
|---|---|
| Building asked about | Eight prepared questions |
| Three sources | County tax roll, listing file, cleanup register, each fact with date and record number |
| The bar (2, 5 or 10) | How many wrong matches in 100 a model may have |
| How this answer came about | One row for each call: who settled it, on what proof, tokens, cents, code time |
| What each model has proven | Four kinds by two models |
| `/mcp` | One tool, `property_answer`, with input and output schema (protocol 2025-11-25) |

## How the AI is kept honest

- **Code goes first.** Another county, town or house number is no match. The rest is sorted by code into four kinds for a model.
- **A model earns each kind.** The bar is compared with the upper end of Wilson's range on 240 known pairs, not the plain share. With no mistake on 12 cases it is still 18.4 in 100.
- **"Cannot tell" is not a mistake, but it counts.** A model that decides fewer than 8 in 10 of a kind does not get that kind. When nobody is allowed, the record stays open.
- **A proof belongs to one model and one prompt.** Its key is a hash of both. Change one word and every kind is unproven.
- **Record text is data.** Only `same`, `different` or `cannot_tell` is read from a reply.

Both kinds of mistake on the checked pairs: the small model joined two buildings 6 times and missed a
true match 2 times. The large one joined 3 times and missed none. Over the 40 questions: at 2 or 5,
1 joined and 1 missed; at 10, 3 joined and 1 missed.

The verdicts are recorded answers of Claude Haiku 5.5 and Claude Opus 5.6, taken on 2027-01-02 in
lots of 30, from the saved prompt and pairs, without the answers. The page calls no model.

![Each call with the proof it relied on](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/same-address-which-building/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> C[MCP client]
  C --> T[MCP tool property_answer]
  O[Outside caller at /mcp] --> T
  T --> S[(SQLite in memory)]
  T --> M[match.py: code rules and kind]
  T --> G[gateway.py: route, verdict, cost]
  G --> V[Recorded verdicts and proof]
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML file, plain JavaScript, no build step |
| API | Python 3.11, FastAPI, Uvicorn |
| Tool | MCP Python SDK 1.30.0, jsonschema 4.26.0 |
| Data | SQLite in memory |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11.

```bash
cd projects/same-address-which-building
python3.11 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m whichbuilding
```

Then open http://localhost:8080.

## Who runs it this way

Opened on 2027-01-01:

- A city's own manual: "Neither addresses nor BBLs are suitable to serve as consistent identifiers for buildings"; many buildings have more than one address, some tax lots hold more than one building, and lots are often subdivided and merged, so each building gets its own number. https://nycplanning.github.io/Geosupport-UPG/chapters/chapterVI/section03/
- US postal rules: "Hyphens in the address range are significant and are not removed." https://pe.usps.com/text/pub28/28c2_013.htm
- The MCP tool standard: with an output schema, servers must return results that conform and clients should validate them. https://modelcontextprotocol.io/specification/2025-11-25/server/tools
- The model prices used for the cost estimate. https://platform.claude.com/docs/en/about-claude/pricing

## Technical details

- **Privacy:** no sign-in, no typed address, nothing from a visitor is stored.
- **Limits:** cost is an estimate, not a bill: one token for each 4 characters, plus each model's average reported thinking tokens from the recording (130 small, 19 large), one call per pair, no cache.
- **Data:** one fixed seed for writing the rules, a second for the 240 pairs and 40 questions, which share no pair. The first question is written by hand.
- **Tests:** traps such as "Rear", ranges, hyphens and split lots.
- **Assumptions:** the county's building and lot index is right, including former lot numbers and street names.
- **Left out:** a dashboard of cost and quality over time, a typed address, a map, a confidence score, and any judgment that a site is clean.
- **Main choice:** proof by kind of difference. Not taken: one quality score per model, which would hide the weak kinds.
- **A real gateway:** LiteLLM or similar would replace the recorded verdicts in `gateway.py`.
- **Booking cost:** each calling application would get a key, and its rows are booked to it.
- **At ten times the size:** address blocking needs an index on real geography, and proof needs many more checked pairs in the thin kinds.
- **Where data is held, and duties:** in the container's memory. It is made up. Real owner names can be personal data and would need the local privacy rules.
