# Search Noise Cutter

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Search results are full of ad pages, copied articles and advice that is out of date. This app
searches a small invented web, tries to filter those pages out with fixed rules and says why.

There is no live demo at present; it runs on your machine. The pages, sites and dates are invented.

![Kept and thrown away pages for a question about power banks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/search-noise-cutter/docs/main.webp)

## Try it

1. Start the app, open it and press **can I fly with a lithium power bank**. It finds 12 pages that look relevant and keeps 4.
2. Read the answer. It is made of sentences copied from kept pages, each with a number.
3. Under "Thrown away", read the reasons: an ad page, a copy of an earlier page, old advice or a page off the subject.
4. Press **how do I renew a passport**. The app says "Not found".
5. Open the **Eval** tab to compare plain keyword search with the app on three topics.

## What it does

| Part of the page | What it does |
|---|---|
| Search | Takes a question and runs the filters |
| Answer | Quoted sentences from the pages, or the model's sentences when it is chosen and usable |
| Thrown away | Each dropped page with its reason |
| What plain keyword search returns | The same question without the filters |
| Eval | The same comparison with pass or fail checks |
| All pages | The 42 invented pages, to read in full |

## How the AI is kept honest

- **Rules decide which pages are dropped.** The optional model rewrites the search and words the answer. Its rewrites can change the order of kept pages.
- **A model quote counts only if it is found on the page.** The match ignores capital letters. The sentence shown to you is the model's own and is not checked against the quote.
- **A dropped page is listed with its reason.** Pages that share too few words with the question, counting built-in synonyms, are never considered and are not listed.
- **A list-style title alone does not remove a page.** The spam score needs more, such as repeated words or sales phrases. These are fixed rules tuned on the invented pages.
- **Matching is by words, so it can be fooled.** Asking how to restart a router after a power outage returns heat pump pages.

![The evaluation comparing plain search with the filtered results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/search-noise-cutter/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Q[Question] --> P[Query planner] --> R[Keyword and vector ranking]
  R --> S[Spam] --> D[Copies] --> T[Old pages] --> O[Off subject]
  O --> A[Quoted answer]
  M[Model gateway, if chosen] --> P
  M --> A
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| API | FastAPI, Pydantic, Uvicorn |
| Search | BM25 and a hashed word vector, written in Python |
| Page | One static HTML file |
| Model | A gateway, used when the model is chosen |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. The rules need no model or key.

```bash
cd projects/search-noise-cutter
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m noisecut.evaluate   # exits 1 if the gate fails
uvicorn noisecut.api:app --port 8080
```

## Technical details

- **Copies:** among the pages considered for a question, those whose three-word runs overlap by half or more count as copies, and the later ones are dropped.
- **Old pages:** a page over 730 days old is dropped when a page of 730 days or less is also in play.
- **Model:** `LLM_GATEWAY_URL` sets the gateway; a shared one is the default. Choosing it sends the question there, with sentences from up to three kept pages and the visitor's network address.
- **Eval:** the pages were written with their labels, so the gate guards against change and does not measure real search.
- **Not included:** real web search, your own documents or a database.
