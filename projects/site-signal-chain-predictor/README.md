# site-signal-chain-predictor

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://site-signal-chain-predictor-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

Architects, engineers and builders want to hear about a project before it is announced. The clues are
scattered: a court filing, a listing, two deeds, a line in city minutes. This demo joins them per site, sets
aside repeats and stale clues, gives a score with its reasons, and drafts a note for a client.

**Live demo: [site-signal-chain-predictor-demo.tanglement.dev](https://site-signal-chain-predictor-demo.tanglement.dev)**

The places, companies and records are invented.

![Quarry Street scored 78, with the hidden link and the records behind it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/site-signal-chain-predictor/docs/screenshot.png)

## Try it

1. On **Quarry Street, lots 14, 16 and 18**, press **Connect signals**. The site scores 78, **Pursue**. Of 9 records, 5 events count. A **Hidden link** shows that lots 14 and 16 were bought by two companies with one registered agent.
2. Press **Pull next week's records**. The sale of lot 16 is cancelled. The link disappears and the score drops to 50, **Watch**.
3. Press **Pull next week's records** again. Lot 18 is sold to a company with the same agent, and city minutes mention a six-storey building. The score rises to 91.
4. Press **Draft client brief**. The note cites record numbers and leaves out the court filings. The line above it says whether a model or the rules wrote it.
5. Add `The owner is getting divorced.` to **Client brief (edit before sending)** and press **Check brief**. You see **Do not send** and the reason.

## What it does

| Part | What you see |
|---|---|
| Does it count? | Each record with its verdict: counted, repeat, too old, undone, or another address |
| Hidden link | Lots bought by different companies that share one small registered agent |
| Not a link | Harbor Row: two lots share an agent, but 2,400 companies use it, so it is a filing service |
| How the score is worked out | The sum behind the score, written out so you can redo it |
| Check brief | What must change before the note goes to a client |

7 Elm Court has five records about one private event and stays at 8.

![Quarry Street at 91 after two more weeks, with a client brief that failed the check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/site-signal-chain-predictor/docs/detail.png)

## Why it is built this way

- **Code sets the score, not a language model.** A person can redo the sum and argue with a weight. Limit: people set the weights by hand. They are not learned from real projects, so the score puts sites in order and is not a probability.
- **One event reported five times counts once.** The same kind of event on the same lot within 21 days is treated as a repeat. Limit: two real events that close together would also be merged.
- **A private life event is a weak clue and stays internal.** Alone it cannot lift a site above 15 points. The brief leaves it out and says that internal records also count. Limit: the check on edited text looks for words, so an unusual phrase can pass.
- **A model has two narrow jobs, and code checks both.** It reads a free-text note and words the brief. A reading must quote the note. A brief must state the right score and cite public records that count. Otherwise the rules answer. Limit: the check does not compare each fact with its record, so a person must read the note.

## Architecture

```mermaid
flowchart LR
  B[Browser: site and week in the address] --> A[FastAPI]
  A --> R[rules.py: lots, repeats, links, score]
  A --> M[reader.py: note reading and brief]
  M -->|optional| G[Model gateway]
  G --> C[Checks in code]
  C -->|passed| B
  C -->|failed| F[Rule-based answer] --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Screen | React 18, TypeScript, Vite |
| Tests | pytest and Vitest |
| Packaging | One Docker image |

## Run it

Needs Docker. The app then answers on http://localhost:8080.

```bash
docker build -t site-signal-chain-predictor .
docker run -p 8080:8080 site-signal-chain-predictor
```

Tests need Python 3.11 and Node 22:

```bash
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
```

## Technical details

- **Model:** `LLM_GATEWAY_URL` points at a gateway that accepts OpenAI-style chat requests. The app sends no key and no model name, so the gateway must choose the model. Without a gateway, or when it fails, the rules answer and the screen says so. It waits 10 seconds for a note and 20 for a brief.
- **State:** the site and the week are in the page address. Visitors do not change each other's view, and back and reload work. The server keeps only its latest reading of the sample note, in memory.
- **Tests:** the scoring rule, broken and restored links, the brief check, model failure, separate visitors and the sum on the screen.
- **Not included:** real data feeds, finding new sites (the lots of each site are given), an estimate of when building starts, address matching beyond the listed spellings, and sign-in.
