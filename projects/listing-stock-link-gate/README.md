# Listing Stock Link Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://listing-stock-link-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A merchant sells a 12 pack under the barcode of one bar. The system links it to stock by barcode,
so each sale takes 1 off the count and 12 off the shelf. This app helps a product team choose which
links may be made without a person, and repairs the count where a link was wrong.

**Live demo: [listing-stock-link-gate-demo.tanglement.dev](https://listing-stock-link-gate-demo.tanglement.dev)**

All merchants, listings and stock are invented.

![Linking on the barcode alone gets 101 of 677 links wrong](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/listing-stock-link-gate/docs/screenshot.png)

## Try it

1. Open the page. Linking on the barcode alone gets 101 of 677 links wrong, so the verdict is **Keep this rule switched off**.
2. Tick **Weight**, then **Variant in the title**. Only 3 links are wrong now, but the verdict is **Not proven yet**: the sample is too small to promise 1%.
3. Tick **Pack count in the title**. The verdict becomes **Switch this rule on**, with the number of wrong links that should stop it. Tick **Price per unit** too, and people get more work for no gain. Untick it.
4. In the list, open **Oat Bar Chocolate, two boxes of six** and press **Ask AI**. The link changes to 12 bars, and four checks test it.
5. Press **Link and correct stock**. The count drops from 1,840 to 1,169, because 61 sales had each taken 1 instead of 12. **Undo link** brings it back.

## What it does

| Part | What it does |
|---|---|
| The rule | Four checks, each with the wrong links it stops and the work it adds |
| Verdict | On, off, not proven or too much work, with the reason and the next step |
| New listings under this rule | Ten sample listings and your own: which the rule would link, and which need a person |
| What it does to stock | The count before and after a link, and how often the listing can still sell |
| Paste your own listings | Up to 200 rows from a spreadsheet, with the line and column of a mistake |
| Copy build spec | The verdict, rule, states, stop line, catalog and test cases as text for a coding tool |

## How the AI is kept honest

- **The model only proposes.** Its answer fills the same form a person uses. The answer links nothing until someone presses the button.
- **Code reads the answer strictly.** An unknown item, or units that are not a whole number from 1 to 144, drops the whole answer. A wrong but possible answer still gets through to the checks.
- **Four checks test a proposal.** They compare weight, pack count, variant and price with the listing. A link that goes against one needs a written reason, but missing data does not. The checks trust the merchant's weight and title, which can be wrong too.
- **It works without a model.** Rules read the title and weight instead, and the page says which of the two you see.
- **The model has no part in the rule.** The rule that links without a person uses code only.

![The 12 pack after the correction: checks, stock and the entry](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/listing-stock-link-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  A[800 checked listings] --> R[Rule and checks in the browser]
  R --> V[Verdict and day 7 stop line]
  N[New or pasted listings] --> R
  R -->|agrees| K[Linked by the rule]
  R -->|against or no data| P[Person]
  P -->|Ask AI| S[FastAPI] --> M[Model behind LLM_GATEWAY_URL]
  P --> E[Stock entries, only added to]
```

## Stack

| Layer | Choice |
|---|---|
| Page and rules | TypeScript, React 19, Vite |
| Server | Python 3.11, FastAPI, httpx |
| Model | An OpenAI-compatible address in `LLM_GATEWAY_URL`, optional |
| Tests | Vitest and pytest |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/listing-stock-link-gate/web
npm ci
npm test
npm run build
cd ..
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn linkgate.main:app --port 8080
```

## Technical details

- **How sure:** the highest true rate shown is an exact binomial bound, 95% sure. The stop line is the smallest number of wrong links in 200 that a rule at your limit would reach less than 5% of the time. It catches a bad rule, not a slightly bad one: at 6 of 200, a rule with 5% wrong links is stopped 94% of the time, one with 2% only 21%.
- **Limits:** the 800 listings come from a fixed seed, with mistake rates we chose and titles in patterns the checks can read. The rule is chosen and measured on the same 800. Expect more mistakes on real listings. Titles: English only.
- **Stock entries:** a change adds an entry; earlier ones stay. The correction assumes the listing has had the same content since its first sale.
- **Privacy:** settings, links and pasted listings stay in your browser. **Ask AI** sends the title, the weight and the catalog to the server, which stores none of them. The server passes on at most 120 questions an hour, without a key or a model name.
- **Tests:** cases worked out by hand, and the figures above, are in `web/src/rule.test.ts` and `web/src/ledger.test.ts`.
- **Not included:** channel connections, sign-in, lots, returns, and an upload for your own checked sample.
