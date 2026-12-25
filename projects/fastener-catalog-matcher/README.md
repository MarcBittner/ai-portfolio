# Quoting fastener requests without guessing

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fastener-catalog-matcher.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A distributor's sales desk gets short requests for bolts, nuts and washers that could mean
several catalog parts, and a wrong pick ships the wrong part. This app matches request lines to
catalog parts by fixed rules and quotes what it can price.

**Live demo: [fastener-catalog-matcher.demo.tanglement.ai](https://fastener-catalog-matcher.demo.tanglement.ai)**

The catalog, prices, stock and requests are invented.

![A five-line request with matched, ambiguous and unmatched lines](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fastener-catalog-matcher/docs/main.webp)

## Try it

1. The page opens with a sample request: two lines matched, two ambiguous, one with no match. Click the row "300 M8 nuts" to see the fields read and the candidate parts.
2. Press **Choose** beside the first candidate, type a reason and press **Approve**. The quote goes from $260.08 to $272.08, and **Audit log** records the override.
3. On **Match an RFQ**, choose **+ free LLM** (active when a model gateway is set), turn on **Simulate a wrong model answer** and press **Analyze**. The model note is rejected and replaced, with its wrong total shown.
4. Press **Refusal RFQ**. The line asking to certify bolts for flight is refused and not priced. The other matched lines are still quoted.
5. Open **Eval**. The regression gate reads passed.

## Screens

| Screen | What it does |
|---|---|
| Match an RFQ | Paste or pick request lines, see outcomes, candidates and the quote |
| Eval | Scores on hand-labelled lines and checks of model text |
| Audit log | Analyses and overrides for your session |

## How the AI is kept honest

- **Code reads, matches and prices the lines.** Rules read quantity, thread, length, grade and finish, and code computes the money. The limit: unread words are ignored, so "500 M8x40 titanium hex bolt zinc" matches a part that is not titanium. An inch length such as 1/2 can be misread as 1.
- **A line is matched when one part fits what the rules read.** The limit: a grade, finish or kind of part that the rules did not read comes from the one part left.
- **A model suggestion is not applied.** A person picks a part, and the page asks for a reason. The limit: there is no sign-in, and a direct API call can name any catalog part.
- **Some wrong model text is caught.** A check compares figures in digits and upper-case part ids in the cover note with the quote, and replaces a note that fails. The limit: a figure in words, or a lower-case id, small count or misplaced right figure can pass.
- **Listed request words are refused before the model.** Rules look for spellings such as certify, flight-critical, guarantee or "ignore previous". The limit: "for aircraft use", another spelling, or a word past character 200 of a line is not caught.

![A simulated wrong answer rejected, with the wrong total shown](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fastener-catalog-matcher/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[api.py: FastAPI]
  A --> P[pipeline.py]
  P --> R[parser.py and matcher.py]
  R --> G[guard.py]
  R --> C[catalog.py]
  P --> Q[quote.py]
  P --> V[verify.py]
  P --> S[(SQLite: overrides and audit)]
  P -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, MUI, Jotai, built with Vite |
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Data | SQLite in memory by default |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer and Node 20 or 22. Run from this folder, then open http://localhost:8080.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m fastener.evaluate
cd web && npm ci && npm run build -- --outDir ../src/fastener/web && cd ..
uvicorn fastener.api:app --port 8080
```

## Technical details

- **Catalog:** 106 invented parts.
- **Price:** unit price times quantity, less 5% from 500 pieces and 10% from 2000, rounded to cents. A huge quantity can fail it. A line where the rules read no quantity is not priced, and a leading number such as a steel grade can be read as one.
- **Request size:** up to 4000 characters. The first 12 non-empty lines are read, each cut at 200 characters.
- **Model:** set `LLM_GATEWAY_URL`. With **+ free LLM**, an analysis makes at most one cover note call and one pick call, for up to 2 ambiguous lines. A suggestion is kept when the reply names a first candidate in the expected form. A refused connection keeps the code's text. Other faults or replies can fail the request.
- **Privacy:** no sign-in. With **+ free LLM**, up to 2 ambiguous lines and their first candidates go to the model. Priced quotes also send counts and total. Model calls carry the visitor's address in a header.
- **Audit:** entries are chained by shortened hashes. Dropping the newest entry is not noticed.
- **Eval:** 48 labelled lines. The gate also needs the exact part on matched lines, 7 planted errors in model text caught, no false alarm on 5 correct texts, and no wrong part on 4 extra test phrasings.
- **Not included:** real supplier data or ordering.
