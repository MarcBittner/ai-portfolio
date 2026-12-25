# Discount rules with a backtest

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Vue](https://img.shields.io/badge/Vue-42b883?logo=vuedotjs&logoColor=white)](https://vuejs.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A shop's discount rules decide what money it gives away. This app lets someone edit those rules
as a table, see which past orders would be treated differently, and publish only after saved
test cases pass.

There is no live demo. Run it on your own machine with the commands below.

The data is invented: the shop, its orders and its test cases are all made up.

![The discount table with a sample order and its matched row](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rulebricks-demo/docs/main.webp)

## Try it

1. On **Decision table**, press **Gold, $750, east**, then **Evaluate**. The page shows 10 percent and the row that matched.
2. Press **raise row 6 to 14%**, open **Version impact** and press the Backtest button. You see how many of 5,000 orders change and the change in revenue.
3. Open **Tests and publish** and press the Publish button. A saved case now fails, so publishing is blocked and the row is named.
4. Press **Accept new outcome**, publish again, then press **Call it** to get an answer from the published version.
5. Back on **Decision table**, ask to "give gold customers 12% over $500" and press **Propose row**. It is rejected because it overlaps two rows. The same request with $1,000 is accepted.

## Screens

| Screen | What it does |
|---|---|
| Decision table | Edit rows, evaluate a sample order, and ask for a change in words |
| Version impact | Replays past orders through the live version and the draft, with totals, the largest changes and a row-by-row difference |
| Tests and publish | Eight saved cases, the publish button, and the address of the published version |

## How the AI is kept honest

- **Code checks a proposed row before you can accept it.** A request that adds an overlap or a gap is rejected. The check cannot tell whether the row matches what you meant: words the default parser does not know are skipped.
- **A model is used only when you tick the box.** By default a small rules parser reads the request and the page says so. A model's proposal goes through the same table check.
- **Conditions run without `eval`.** Each row becomes a short expression that a reader with a fixed list of allowed parts turns into a test. Function calls and attribute access are refused.
- **Publishing needs passing cases and a table check.** The server runs both. The check can miss a gap or overlap when limits have more than six digits, because row expressions round them. A person can also change what a case expects with the accept button.

![A publish blocked by a failing saved case](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rulebricks-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Vue page] --> A[FastAPI app]
  A --> P[Request parser]
  A -->|optional| M[Model gateway]
  P --> V[Table check]
  M --> V
  A --> E[Row evaluator]
  A --> S[Versions and cases in memory]
  A --> O[5,000 generated past orders]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Vue with TypeScript, built by Vite |
| Server | Python, FastAPI, Pydantic |
| Data | In memory, per browser tab |
| Model | An optional gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 or newer and Node 18 or newer.

```bash
cd web
npm install
npm run build
npm test
cd ..
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m uvicorn rulebricks_demo.api:app --port 8000
```

Then open http://localhost:8000.

## Technical details

- **Order of rows:** the first matching row wins. A table can be edited freely; publishing is refused when the check reports an overlap or a gap.
- **State:** held in memory for each session id, and lost on restart. At most 400 sessions are kept.
- **The curl and Python snippets on the page** send no session id, so they reach a shared session that does not hold the versions you published. Use the Call it button, or add the `x-session` header.
- **Limits:** a discount is 0 to 50 percent. Asking the Ask box for 51 or more currently ends in a server error instead of a message.
- **Backtest:** the orders come from a fixed seed. The list shows at most 100 changes, largest first.
- **Not included:** sign-in, saved storage and a real shop system.
