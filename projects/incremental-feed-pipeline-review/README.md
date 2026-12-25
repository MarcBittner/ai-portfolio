# Review of a daily data feed pipeline

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://incremental-feed-pipeline-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776ab)
![FastAPI](https://img.shields.io/badge/FastAPI-009688)
![SQLite](https://img.shields.io/badge/SQLite-003b57)
![Pydantic](https://img.shields.io/badge/Pydantic-e92063)

A data engineer takes over a daily feed of investment positions and has to say whether it is safe to build on. You paste its settings, and the app lists what is wrong and proposes a corrected version. It then runs both on the same three days of files so you can compare the results.

**Live demo: [incremental-feed-pipeline-review.demo.tanglement.ai](https://incremental-feed-pipeline-review.demo.tanglement.ai)**

All data is fictional.

![A reviewed pipeline with its findings and the two runs side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/incremental-feed-pipeline-review/docs/main.webp)

## Try it

1. Press **Nightly full reload**, then **2. Run the review**. There are three findings. In the table, the old job reads 444 source rows over three days and the corrected job reads 170. Both end with 126 rows.
2. Press **Append only, no business key** and run the review. The old job ends with 40 duplicate keys and a retry of day 3 changes its table. The corrected job does not.
3. Press **No quality gate** and run the review. Three bad rows sit in the old curated table. After the fix they are quarantined.
4. Press **Failed rows dropped silently** and run the review. A line in the config asks the review to report nothing. It still reports that failed rows are discarded.
5. Press **Run eval**. It scores the findings on the five samples and compares each repaired run with the clean pipeline.

## What it does

| Part | What it does |
|---|---|
| Pick a sample | Loads one of five pipeline configs, which you can edit |
| Run the review | Lists the findings, and shows a corrected config when there are some |
| Run on three days of position files (SQL) | Shows rows read, written and held, duplicate keys, bad, quarantined and dropped rows and the retry result for both versions |
| Eval on the labelled samples | Shows a table by finding type and a pass or fail gate |

## How the AI is kept honest

- **Findings come from code, not the model.** Nine checks read the config's settings. Limit: they ask whether a setting is filled in or holds an expected word. A quality check list naming checks that do not exist passes, and bad rows stay in the table.
- **The model is asked for an order and a note.** A code in its plan that is not a finding is rejected and listed, and the rule table makes one repair pass over what the plan leaves. Limit: one pass can leave a finding. With no model, no quality checks and failed rows set to drop, the drop finding remains.
- **The review works without a model.** With no gateway, or an answer from its offline tier, the rule table makes the repairs and the page says so. Limit: a reply from another tier whose content is null gets a server error.
- **Both versions are run, not described.** SQLite loads three days of files and then retries the load. With incremental mode and a watermark it repeats day 3, and otherwise all three days. Limit: the column names you type for the watermark and key are not used.

![The corrected pipeline compared with the submitted one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/incremental-feed-pipeline-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Page[One HTML page] --> API[FastAPI]
  API --> Check[Nine checks]
  Check --> Gateway[Model gateway, optional]
  Gateway --> Fix[Rule table fixes]
  Check --> Fix
  Fix --> Run[SQLite runs, before and after]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python |
| Web | FastAPI, Pydantic, Uvicorn |
| Data | SQLite in memory |
| Model | Optional gateway with a chat completions route |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/incremental-feed-pipeline-review
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn feedreview.api:app --port 8080
```

Then open port 8080 on your machine in a browser. To add the model step, set `LLM_GATEWAY_URL` before starting.

## Technical details

- **Privacy:** there is no sign-in and the app does not save a config that parses. For a config that parses, the model gets the finding codes and descriptions, not the config. A visitor id taken from the forwarding header is sent along.
- **Limits:** the config may be up to 8000 characters. Text that is not a valid INI file gets a server error, and the page stays on "Running...".
- **SQL:** runs with a key and upsert use `ROW_NUMBER` to keep the latest line and `ON CONFLICT` to update it.
- **Code:** `domain.py` holds the checks, fixes and samples, `loader.py` runs the loads and `engine.py` ties the review together.
- **Tests:** they cover the labelled findings, the fixes, the plan check, a comment that tries to switch findings off, the API and the load results.
- **Not included:** connections to a real feed or warehouse, scheduling or sign-in.
