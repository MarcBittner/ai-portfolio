# Ad copy review where each flag shows its rule

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ad-copy-flag-tracer-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Marketing teams write ads, and reviewers have to say which lines break a rule and why.
This app reviews an ad, marks the risky lines and shows the rule behind each mark.
It also tests whether a proposed change to a rule would make the review worse.

**Live demo: [ad-copy-flag-tracer-demo.tanglement.dev](https://ad-copy-flag-tracer-demo.tanglement.dev)**

All brands, ads, rules and past decisions are invented.

![A reviewed ad with its flags and the rule behind each one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ad-copy-flag-tracer/docs/main.webp)

## Try it

1. Press **Wellness drink: product page**. Three lines are flagged, each with its rule and policy section. An earlier decision shows where one is close enough.
2. On the flag for "Guaranteed delivery in two days.", press **Dismiss**. The release gate below now counts 1 case from your decisions.
3. Press **Drop 'prevents' from the disease rule to cut false alarms**. The change is blocked, because the rule would now miss an ad about preventing colds.
4. Press **Exempt shipping promises from the no-promises rule (from reviewer dismissals)**. It says Ship: the shipping line is no longer flagged.
5. Under Translate a written rule into logic, press **Read with code (quoted terms)**. The logic appears, both example ads pass their test, and the rule is accepted.

## What it does

| Part | What it does |
|---|---|
| Review an ad | Three sample ads, or your own text for one of three industries |
| Flags and their trace | Which agents ran, then each flag with rule, version, source, the patterns of the rule and any close earlier decision |
| Release gate | Scores a proposed rule change against labelled ads and your decisions |
| Translate a written rule into logic | Turns a written rule into a pattern and tests it on two example ads |

## How the AI is kept honest

- **The review itself uses no model.** Text patterns and a keyword router decide the flags. The limit: wording the patterns do not list gets through. "Approval is assured" is not flagged.
- **A drop in one rule's score blocks the change.** The gate compares precision and recall rule by rule, so a gain on one rule does not hide a lower score on another. The limit: it scores whole ads, so a lost flag goes unseen if the same rule still fires elsewhere in that ad. It reports a result and changes no rule.
- **Words the model adds are dropped.** A term it returns is kept only if that text appears in the rule you typed. The limit: the match is on raw text, so a short term can match inside a longer word, and a wrong word taken from the rule stays.
- **A translated rule is tested before it is accepted.** It has to flag one example ad and pass the other. The limit: two examples are a small test, and accepting a rule does not add it to the review.

![The release gate after a reviewer decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ad-copy-flag-tracer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Keyword router] --> C[Pattern rules] --> F[Flags and earlier decisions]
  F -->|reviewer decision| G[Release gate]
  A -->|quoted terms| O[Code reader] --> T[Two example tests]
  A -->|Ask the model| M[Model gateway] --> W[Word filter] --> T
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file with its own script |
| Model | Optional, only to translate a written rule, through a chat completions gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from the project folder, then open http://localhost:8080.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m adtrace.evaluate
uvicorn adtrace.api:app --port 8080
```

## Technical details

- **Rules:** eight of them, run by four agents: claims, disclosure, health and comparison. The claims agent runs for each ad; the others run when the industry has rules for them and the ad holds their keywords.
- **Earlier decisions:** the closest one is picked by shared words with the same rule, not by meaning. Below a 15% overlap none is shown.
- **Scoring:** the labelled set has 28 ads, written by hand in `src/adtrace/data.py`. Production rules score below full precision on two rules, and the page lists those false alarms.
- **Privacy:** your ad text and decisions go to the server and stay in memory until a restart or until newer ones push them out. The browser keeps a random workspace id that separates your decisions from other visitors'. **Ask the model** sends the rule text and your network address to the model gateway.
- **Limits:** your own ad can be at most 2,000 characters. The policy names are labels only; no policy documents sit behind them.
- **Without a model:** the review and the gate work the same, and the model button says no gateway is configured.
- **Not included:** sign-in, a database, publishing or editing of rules, image or video ads.
