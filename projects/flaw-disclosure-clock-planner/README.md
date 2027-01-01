# Who is told what after a flaw report

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://flaw-disclosure-clock-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A researcher reports a flaw, a mistake someone could misuse, in a wallet app (an app that holds money). Whoever handles
security must decide who hears what, and when. This page turns a report into that plan.

**Live demo: [flaw-disclosure-clock-planner-demo.tanglement.dev](https://flaw-disclosure-clock-planner-demo.tanglement.dev)**

The company, the reports, the dates and the house rules are made up.

![The plan by clock and role, with the words each reader gets](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/flaw-disclosure-clock-planner/docs/screenshot.png)

## Try it

1. Leave **It affects only our app** selected and press **Work out the plan**. You get 8 steps and a full public notice on Day 15.
2. Press **The repair slips five days**. **What changed, and why** lists 2 added and 3 moved steps. The notice moves to Day 20.
3. Choose **It sits in a library others use**, press **Work out the plan**, then **We see it being used**. The other projects are called first, and a short notice goes out four hours later.
4. Read **The public notice** and open **Earlier notices**. Refused sentences are crossed out, each with its reason. **Reset sample data** starts again.

## What it does

| Part | What it does |
|---|---|
| The report | Three made-up cases: our app only, a shared library, already public |
| Change one thing | A late repair, early publication, or the flaw being used |
| What changed, and why | Each step added, moved or reworded, with a reason |
| The plan | Hour, role, action, and the exact words each reader gets |
| If someone asks | The only answer allowed to outsiders in each time window |
| A tempting release note | A note that names the flaw, checked against what readers may know |
| The public notice | Sentences, the fact behind each, and the refused ones |

## Why it is built this way

- **Nothing reaches a wider group before the repair.** Support and the public get no word of the flaw until the repair is out and seven quiet days have passed, unless it is public or used.
- **Affected projects come first.** In the library case they are warned the day the flaw is confirmed. A late repair asks them to hold their own release.
- **No sentence without a fact.** Each notice sentence names a fact and the hour it went on record. "No user was affected." has no fact, so it is always refused.
- **Messages are checked for giveaways.** A release note can reveal a flaw. Each message and answer is searched for words its reader may not learn yet. The limit: this is a short word list, so a hint in other words would pass.
- **Rules, not a model.** The same input always gives the same plan, so every date can be traced.

![The public notice with the fact behind each sentence and the refused sentences](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/flaw-disclosure-clock-planner/docs/detail.png)

## Who runs it this way

- [FIRST guidelines for disclosure with several parties](https://www.first.org/global/sigs/vulnerability-coordination/multiparty/guidelines-v1.1): give vendors a quiet period unless the flaw is already public or used, keep the reporter informed, and note that one repair can reveal the flaw in another product.
- [CERT guide on active use](https://certcc.github.io/CERT-Guide-to-CVD/howto/coordination/active_exploitation/): evidence of use is a strong reason to publish sooner.
- [ISO/IEC 29147, free preview](https://www.vde-verlag.de/iec-normen/preview-pdf/info_isoiec29147%7Bed2.0%7Den.pdf): its scope covers how vendors receive reports and publish repairs, and says coordination matters most with several vendors.
- [RFC 9116](https://www.rfc-editor.org/rfc/rfc9116.html): `security.txt`, the file that tells a researcher where to write. It sets no response times.

The day counts here are made-up house rules, not taken from these documents.

## Architecture

```mermaid
flowchart LR
  B[Browser page: app.js] -->|report and change| A[FastAPI: api.py]
  A --> R[rules.py: timeline, word check, notice]
  R --> B
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and JavaScript, no build step |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Data | None stored. The made-up cases live in `rules.py` |
| Tests | pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/flaw-disclosure-clock-planner
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m disclosureclock
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** there is no sign-in, no stored data and no typed text. The request holds one report choice and one change.
- **Visitors:** each plan is computed from the request, so visitors cannot change each other's view.
- **Limits:** one change at a time. Times are whole hours counted from Day 1. The word check reads English only.
- **Tests:** every report with every allowed change, for order, notice facts and the word check.
- **Assumptions:** one security lead runs the case, other projects answer at once, and all release on one agreed day.
- **Left out:** chat, severity scores, sending messages, how any flaw works, and a language model.
- **Main choice:** plain rules in code. Not taken: a model writing the notice, which would need its own fact check.
- **Ten times the size:** cases and house rules move out of code into versioned files, and plans are saved with an approval history.
- **Personal data:** none is collected. A real tool would hold reporters' contact details and fall under data protection law.
