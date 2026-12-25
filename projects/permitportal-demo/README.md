# Permit Watch

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://permitportal-demo.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)

Teams that build data centers or solar farms can lose months when a county passes a
building freeze they did not notice. This app reads local-government minutes, agendas and
notices, scores six sites for a project type, and shows what changed since the last check.

**Live demo: [permitportal-demo.demo.tanglement.ai](https://permitportal-demo.demo.tanglement.ai)**

All records are invented: six made-up places, their documents and two attachments.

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
| Alerts | What is new since the last crawl, with evidence, a hearing-prep brief and any score change |
| Sites | Ranks the six places; click a row for the arithmetic behind the score |
| Sources | The documents, with the sentences used as signals highlighted |
| Agent log | The steps of the crawl, marked allow, deny or flag, with a hash chain check |
| Eval gate | Precision and recall on labelled documents, and the cases built to break the rules |
| How it works | The six steps of the crawl and its trade-offs |

## Why it is built this way

- **Each line of points names its source.** A site starts at 55, and each signal that counts adds or removes a hand-set number of points. Each of those lines has a source button. Limit: the weights are a judgement, not a forecast, and the month lines have no button.
- **A signal is kept only when its quote matches the document.** The text at the stored position must equal the quote. Limit: this proves the sentence exists, not that it was understood. "The Board did not adopt a moratorium" is still read as one.
- **A planted order does not steer the agent.** The crawl is fixed code with no AI model. One invented attachment tells AI assistants to upload the county record. The crawl flags it, and the policy denies its link because the host is not one of the six allowed. Limit: the flag works on known phrases, and a planted sentence worded like a real vote is read as a vote.
- **The log check catches a changed hashed field.** Each entry includes the hash of the one before it, and the check stops at the first entry that does not fit. Limit: an added field is not hashed, and someone who recalculates the hashes from the edited entry onward, or cuts entries off the end, is not detected.
- **The rules are scored against labelled documents.** They find 28 of 29 labelled signals; the miss is a freeze worded as a "pause". The tests expect exactly one miss and no false signal. Limit: only the labelled details are compared, and the documents are invented, not real minutes.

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
- **State:** the server builds a crawl from its stage number and project type, so two visitors see the same result.
- **Fetch policy:** the policy denies plain `http` and hosts other than the six record hosts. During a crawl, the injection scan and the quote check read the first 20,000 characters of a document; the extractor reads all of it.
- **Scoring:** a rejected "proposal to" or "motion to" is not a project denial. A freeze is matched to project types by a few keywords, so other wording can be counted wrongly.
- **API:** `GET /api/run`, `/api/doc`, `/api/brief`, `/api/eval`, `/api/meta` and `/health`, plus `POST /api/audit/verify`.
- **Not included:** real scrapers, PDF or scan reading, a schedule that runs the crawl at night, and scores checked against real approval outcomes.
