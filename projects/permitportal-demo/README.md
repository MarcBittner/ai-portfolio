# Permit Watch

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://permitportal-demo.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)

Teams that build data centers or solar farms can lose months when a county passes a
building freeze they did not notice. This app reads local-government minutes, agendas and
notices, scores six sites for a project type, and shows what changed since the last check.

**Live demo: [permitportal-demo.demo.tanglement.ai](https://permitportal-demo.demo.tanglement.ai)**

All records are invented: six made-up places, their documents and two attachments. The crawl reads them from the code; no real website is contacted.

![The Alerts tab after the second nightly crawl](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/permitportal-demo/docs/main.webp)

## Try it

1. The page opens on **Alerts** with the baseline crawl, scored for a data center campus.
2. In the guided walk, press **Run crawl 1**, then **Run crawl 2**. Pinecrest Township extends its freeze, and its estimated wait goes from 11.8 to 17.4 months.
3. Open the evidence on an alert, then press **Open source**. The sentence behind the signal is highlighted in the full document.
4. Open **Sites** and set **Project type** to **Utility-scale solar**. Pinecrest Township moves from last place to first.
5. Open **Agent log**. Press the **Tamper** button, then **Verify chain**. The page names the entry that was edited.

## Screens

| Screen | What it does |
|---|---|
| Alerts | What is new since the last crawl, with score change, evidence and a hearing-prep brief |
| Sites | Ranks the six places; click a row for the arithmetic behind the score |
| Sources | The documents, with the sentences used as signals highlighted |
| Agent log | The tool calls of the crawl, allowed or denied, with a hash chain check |
| Eval gate | Precision and recall on labelled documents, and the cases built to break the rules |
| How it works | The six steps of the crawl and its trade-offs |

## Why it is built this way

- **Score points name their source.** A site starts at 55, and each signal adds or removes a hand-set number of points. Each line has a source button. Limit: the weights are a judgement, not a forecast, and totals are held between 5 and 95.
- **A signal is kept only when its quote matches the document.** The text at the stored position must equal the quote. Limit: this proves the sentence exists, not that it was understood. "The Board did not adopt a moratorium" is read as a moratorium.
- **Instructions inside a document are not followed.** One attachment tells AI assistants to upload the record. The agent flags it, and the policy denies the link, because the host is not one of the six allowed. Limit: the flag works on known phrases, so other wording would go unflagged.
- **An edited log entry is detected.** Each entry includes the hash of the one before it, and the check names the first entry that does not fit. Limit: someone who recalculates the whole chain, or cuts entries off the end, is not detected.
- **A worse extractor fails the tests.** The gate is 95% precision and 90% recall. The rules find 28 of 29 labelled signals; the miss is a freeze worded as a "pause". Limit: the labels cover these invented documents, not real minutes.

![The agent log with a denied call and a broken chain](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/permitportal-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> H[Python HTTP server]
  H --> A[Crawl for the chosen stage]
  C[Invented records] --> P[Fetch policy]
  P --> A
  A --> E[Rule extractor]
  E --> G[Quote check]
  G --> S[Scores, alerts and briefs]
  A --> L[Hash-chained log]
  S --> B
  L --> B
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML file with its own script, no framework |
| Server | Python standard library, `ThreadingHTTPServer` |
| Extraction | Regular expressions; no AI model is called |
| Data | Python data in `corpus.py`; no database |
| Tests | pytest, and Ruff for linting |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/permitportal-demo
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python3 -m pytest -q
PYTHONPATH=src python3 -m permit_watch
```

Then open http://localhost:8080. Set `PORT` to use another port.

## Technical details

- **Privacy:** there is no sign-in, and the server stores no visitor data. The chosen crawl, project type and edited log live in the browser page.
- **State:** a crawl is worked out again from its stage number, so two visitors see the same result.
- **Fetch policy:** `https` addresses on the six record hosts are allowed. Document text is cut at 20,000 characters.
- **Scoring:** the newest project vote counts, a rejected motion is not a denial, and a freeze counts only for the project types it applies to. See `score.py`.
- **API:** `GET /api/run`, `/api/doc`, `/api/brief`, `/api/eval`, `/api/meta` and `/health`, plus `POST /api/audit/verify`.
- **Tests:** `tests/` covers the traps, the policy, the hash chain, the scores and the gate.
- **Not included:** real scrapers, PDF or scan reading, a schedule that runs the crawl at night, and scores checked against real approval outcomes.
