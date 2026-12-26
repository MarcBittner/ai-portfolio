# AI license desk for a journal publisher

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-corpus-license-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An AI company offers a journal publisher millions for its archive. Part of what it asks for may not
be the publisher's to sell, and part may cost more in lost subscriptions than it brings in. This desk
shows which rights can be granted, what the offer is really worth, and which counter-offer to send.

**Live demo: [ai-corpus-license-desk-demo.tanglement.dev](https://ai-corpus-license-desk-demo.tanglement.dev)**

The publisher, journals, buyers and amounts are invented.

![Four offers and the advice to counter the largest one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-corpus-license-desk/docs/screenshot.png)

## Try it

1. Open **Offers**. **Northlight Models** offers $5,400,000, and the desk says -$1,016,003 would be left. Below are the 11 rules the draft breaks.
2. Press **Find the best counter**. Three routes appear, from signing now to waiting for permissions.
3. Press **Use this counter** on the row "Inside the buyer's deadline". The fee falls to $1,006,000, but $672,914 is left. A brief and a reply are ready.
4. Open **House rules**. In the row "Copyright transfer, silent on machine use", set **Model training** to **No**. The advice for Northlight Models changes to **Decline**.
5. Open **Read a letter**, press **Use the sample letter**, then **Read the letter**. Each term shows its sentence, or says it was not stated. Press **Add to offers**.

## Screens

| Screen | What it does |
|---|---|
| Offers | The answer to each offer, rights by block and use, the money, broken rules, counters and letters |
| Read a letter | Turns a pasted letter into terms, with the sentence behind each one |
| Rights ledger | What the authors signed for each block of articles. Edit it, or load your own CSV |
| House rules | Which agreement allows which use, the rate card, expected losses and when to stop |

## How the AI is kept honest

- **The model reads the letter. It does not give the advice.** Written rules read the letter first, then a model may add to it. Rights, money and counters are plain code. The limit: the rules match words, so check the table.
- **A model value needs a sentence from the letter.** Code looks the quote up in the text and drops the value if it is not there. A fee must also be a figure in that sentence. The limit: the quote can be real and still be misread.
- **The model may make the terms stricter for you, not softer.** If it finds a protection the rules missed, the page asks you to press **Accept this reading**. If the rules read the opposite, the model's value is dropped. The limit: a fee, term or deadline the rules missed is filled in from the model if its quote states that number.
- **Silence counts against the publisher.** If the letter does not mention an audit, deletion or later models, the desk assumes the worse case and says so. Exclusivity is the exception: it counts only when asked for.
- **The page says who did the reading.** With no model, or one that fails, it shows "Rules only, no model" and the rules' reading stands. The limit: it says that a model answered, not that it was right.

![The counter in use, with the rights it keeps and what is left](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-corpus-license-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  L[Rights ledger and house rules] --> E[engine.ts: rights, money, counter]
  E --> P[React page]
  P --> W[letters.ts: brief and reply]
  P -->|letter text| A[FastAPI]
  A --> R[reader.py: rules, then checks]
  R -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page and engine | TypeScript, React 19, Vite |
| Server | Python 3.11, FastAPI, Uvicorn, httpx |
| AI | Optional chat completions gateway, `LLM_GATEWAY_URL` |
| Data | The browser's own storage. No database |
| Tests | Vitest, pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/ai-corpus-license-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm test
npm run build
cd ..
pytest
PYTHONPATH=src python -m uvicorn licensedesk.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **How a counter is found:** with the clauses fixed, each block's money depends on that block alone. The engine tries the clause combinations and picks the best uses block by block. On 60 random small deals a test tries each combination and gets the same result, within the $1,000 rounding of the fee.
- **Fee of a counter:** the buyer's own price level against the rate card, applied to what is left. An offer under the card is raised to the card.
- **Guesses:** the expected subscription losses are assumptions. The page shows how far off they can be before the deal misses your minimum.
- **Clearing permissions:** each request is assumed to succeed in the time and at the cost you set.
- **Privacy:** offers, ledger and rules stay in the browser. A letter goes to the server, and to the model if one is connected. It is not stored.
- **Model settings:** `LLM_MODEL` and `LLM_API_KEY` are optional. The server makes at most 12 model calls a minute, then uses the rules.
- **Not included:** legal advice, sign-in, sharing between people, currencies other than US dollars, and contracts already signed.
