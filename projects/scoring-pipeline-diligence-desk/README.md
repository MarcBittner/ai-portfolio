# Scoring Pipeline Review Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://scoring-pipeline-diligence-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A job that ranks creators by "momentum" crashes on bad data and, worse, sometimes finishes
with the wrong ranking. This app runs a first technical review of it: what breaks, which
risks to fix first, and a hardened rerun beside the old one.

**Live demo: [scoring-pipeline-diligence-desk-demo.tanglement.dev](https://scoring-pipeline-diligence-desk-demo.tanglement.dev)**

All creators and their numbers are invented.

![The risk register with unit drift ranked first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/scoring-pipeline-diligence-desk/docs/main.webp)

## Try it

1. Press **Run technical review** with all seven defect boxes ticked. "What crashes" lists a type error and a divide-by-zero with the creators that cause them.
2. Read **Risk register**. F-1 is unit drift in one source, with 8 creators affected and a risk of 20.
3. Read **Inherited job vs hardened job**. The old job gives no scores. The hardened one scores 22 creators, leaves 2 stale ones unscored, and agrees with a clean feed at 0.892.
4. Leave only the unit drift box ticked and run again. The old job now finishes, with rank agreement 0.538. The hardened job reaches 0.998.
5. Press **Write talking points** for short lines a founder could use with investors. "Written by" names the model or the template.

## What it does

| Part of the page | What it does |
|---|---|
| Run technical review | Seven problems to add to a seeded feed of 24 creators over 30 days |
| What crashes | Runs the old scorer one creator at a time and groups the errors |
| Risk register | Impact times likelihood, with evidence, a fix and when to do it |
| Old and hardened jobs | Scores, property checks and rank agreement, side by side |
| Talking points | Phrases the top three findings |
| Eval table | Each defect alone on three seeds, from a stored report |

## How the AI is kept honest

- **Code finds and ranks the risks; the model words the talking points.** Impact comes from a fixed table and likelihood from the share of creators affected. The impact values are judgement calls written into the code.
- **An unknown finding id or number gets the reply replaced by a template.** The check reads ids and digits. A true number tied to the wrong finding, a number written as a word, or a claim with no number passes.
- **The crash table comes from running the old scorer.** The errors are the ones Python raises on this data, shown with the line that raised them. It covers crashes only, not wrong results.
- **The hardened job is checked for behaviour, not only for finishing.** Tests look at score range, repeat runs, row order and re-delivered rows. A corrected re-delivery of a day already seen is dropped.
- **Silent errors are measured by how far the ranking moves.** The comparison point is the same hardened job on a defect-free feed, which is a reference and not proof of the right answer.

![The old job and the hardened job side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/scoring-pipeline-diligence-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  G[Seeded feed with chosen defects] --> D[Detectors] --> R[Risk register]
  G --> O[Old job]
  G --> H[Hardened job]
  R --> A[Talking points]
  A -->|if configured| M[Model gateway]
  M --> V[Id and number check] --> P[Page]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| API | FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Model | A gateway set with `LLM_GATEWAY_URL`; a template without it |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. The model is optional.

```bash
cd projects/scoring-pipeline-diligence-desk
./run.sh setup
./run.sh test
./run.sh eval gate   # exit 1 if the review misses a class or flags a false one
./run.sh serve       # http://127.0.0.1:8061
```

## Technical details

- **Defects:** duplicate deliveries, missing or negative counts, zero followers, one source reporting in thousands, stale creators, a view spike and late rows.
- **Hardened job:** drops repeat rows, quarantines bad views and followers, sorts and windows by date, repairs a drop of about 1000 times in source B, replaces views above 10 times the median, fills zero follower counts and scores by rank.
- **Its limits:** the unit repair looks at source B only, and engagement counts are not validated.
- **Eval:** all seven classes are found on each seed, with no false findings on clean feeds. The defects and detectors were written together, so this guards the review rather than measuring it on real data.
- **Privacy:** the model receives the top three findings and a few counts, not the feed.
- **Not included:** a database, uploads of your own feed, or any real product's score formula.
