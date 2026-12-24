# AI Pilot Margin Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-pilot-margin-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

Teams at a consumer brand each say their AI pilot is worth a fortune. The person who owns AI has a few build weeks and
some cash. This desk recounts each claim as margin that would not have come anyway, then says what to scale, fix, test
or stop this quarter.

**Live demo: [ai-pilot-margin-desk-demo.tanglement.dev](https://ai-pilot-margin-desk-demo.tanglement.dev)**

The brand, its teams, pilots and numbers are invented.

![The quarter: what the pilots claim, what stands up, and the decision on each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-pilot-margin-desk/docs/screenshot.png)

## Try it

1. Press **Open the biggest claim**. The ad studio claims $4.2M. The bridge shows that most of it would have come without the tool. The test is too small to prove the rest.
2. Go back and press **Read the new claim**, then **Read the note** and **Add to the review**. The win-back team never mentions a comparison group, so the answer is **Test first**, with questions for the owner.
3. Press **Load the owner's reply**, **Read the note** and **Update the review**. Win-back moves to **Scale now**. Retention can take one rollout, so the cancel-save agent moves to **Next in line**.
4. On **This quarter**, set **One-off cash** to 70,000. The stock forecast enters the plan and another pilot leaves it. **Undo** takes it back.
5. Press **Open the memo**, then **Copy the memo**. **Reset sample data** starts over.

## Screens

| Screen | What it does |
|---|---|
| This quarter | The decision on each pilot, with its reason and next step, beside the limits you can change |
| New claim | Turns an owner's note into numbers, and lists what to ask |
| Memo | The plan as text for leadership |
| Your own pilots | Loads your table by paste or file, and saves it as CSV |

Press a pilot's name for its bridge from claim to money, its test result and a form with its numbers.

## How the AI is kept honest

- **Code decides, the model only copies numbers.** The model reads the owner's note. It has no field for a decision, and other keys in its answer are ignored. It can still put a number in the wrong place, so the page shows the source words before you add the pilot.
- **A number needs the note's own words.** The model must quote the note. Code refuses a number when the quote is not in the note, or the number is not in the quote.
- **Without a random comparison, a claim counts zero.** Last month against this month is not enough. The desk then gives a test size and the gain it is meant for. If the true gain is smaller, that test is too small.
- **Hours are money only where a budget is cut.** A visibility score without orders counts zero too. Both can still be useful. The desk does not price that.
- **The screen says who read the note.** If no model answers, fixed rules read it. They know common phrasings, not free prose.

![The cancel-save agent: from a claim of $3.2M to $41K](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-pilot-margin-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, numbers kept in the browser] -->|pilots, limits, order costs| A[FastAPI]
  A --> E[Margin of each pilot] --> P[Best set for the quarter] --> W[Reasons and memo]
  B -->|owner's note| N[Note reader]
  N --> L[Language model, if set] --> C[Quote check]
  N --> R[Fixed rules] --> B
  C --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, httpx |
| Page | TypeScript, React 18, Vite |
| Data | No database: the browser keeps the numbers |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/ai-pilot-margin-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
npm run build
cd ..
python -m uvicorn margindesk.main:app --port 8080
```

## Technical details

- **Counting:** gain over the comparison group, times margin per order, less extra discounts, running cost, one-off cost and the weeks before launch. The low end of a one-sided 95% range is used unless you choose otherwise.
- **The plan:** code tries each combination of the pilots that pay, within build weeks, cash and rollouts per team. A pilot that works on people another one already kept gets fewer of them.
- **Safety rules:** a pilot over its limit waits, whatever it earns. A clean but small sample is not enough: a 1% limit needs 268 results with none bad.
- **Privacy:** pilots stay in the browser's local storage. The server keeps no copy. If a model is connected, the text of a note goes to it.
- **Model:** set `LLM_GATEWAY_URL` to an OpenAI-compatible address, with `LLM_GATEWAY_KEY` and `LLM_MODEL` if it needs them.
- **Limits:** 14 pilots, one kind of order, one year. A customer won in that year counts with 12 months of orders, so part of the money comes later. Adding up low ends is cautious. Tests take no build weeks here.
- **Not included:** sign-in, live data from shop or ad systems, tracking after launch.
