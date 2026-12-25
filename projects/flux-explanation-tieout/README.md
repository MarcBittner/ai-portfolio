# Flux explanation tie-out

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://flux-explanation-tieout-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

At month end, accountants must say why each cost changed. An AI agent can write that in seconds, and
it sounds right even when it is wrong. This app checks each sentence against the ledger, and asks a
person only for what the books cannot know.

**Live demo: [flux-explanation-tieout-demo.tanglement.dev](https://flux-explanation-tieout-demo.tanglement.dev)**

The company, its suppliers and all amounts are invented.

![A fluent explanation whose total ties, refused by four checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/flux-explanation-tieout/docs/screenshot.png)

## Try it

1. Read the draft for **6100 Professional fees**. Its total matches the change, and it is still refused: 5 of 8 checks fail. It hides a supplier that left and one that is new, and gives a reason that no bill mentions.
2. Press **Have the agent write it**. Three drivers now tie to their lines. One question is left for you, because the ledger cannot know why **Tally Interim Staff** stopped.
3. Type an answer and press **Save answer**, then **Sign off**. Now press **Post a late bill**: the signature falls, and the page shows which line broke it.
4. Open **6200 Office rent** and press **Have the agent write it**. The cost did not rise, one bill was posted twice. Press **Post the correcting entry** and there is nothing left to explain.
5. Press **Run the agent on every open account**. Where a draft passes, press **Break this draft on purpose** to see which check stops each kind of mistake.

## What it does

| Part | What it does |
|---|---|
| Accounts | The change per account and what stands in the way of a signature |
| Draft and checks | Each driver with its amount, the lines it cites, and eight checks |
| Only a person knows this | Questions the ledger cannot answer; the answer is marked as a person's |
| Proposed correcting entry | For a bill posted twice, an accrual not reversed, or a cost in the wrong account |
| Flux memo | The text for the close file, with open items named |
| Your limits and your ledger | Your own CSV and your own thresholds |

## How the AI is kept honest

- **The model never sets the number that counts.** It cites ledger lines, and code adds them up. A draft whose amount differs by a cent is refused.
- **Netting cannot hide a large movement.** Cloud hosting changed by only $2,600, but two large moves cancel out, so it still needs an explanation. Moves below your limit, or that cancel out within one supplier, are not flagged.
- **A reason needs a source.** It must quote the memo of a cited line, or come from a person. Outside the quote only plain words for amounts and movement pass, so "up on a new product launch" is refused. Code cannot judge whether the memo itself is true.
- **One repair, then rules.** A refused draft goes back to the model once with the exact problems. If that fails or no model answers, fixed rules write the draft and the page says so.
- **A signature belongs to one state of the books.** It is tied to the lines, the draft and the answers. Change one and the account reopens.

![The agent's draft tied to its lines, with one question left for a person](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/flux-explanation-tieout/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, keeps the work] --> A[FastAPI]
  A --> L[Ledger and what its lines prove]
  A --> G[Agent]
  G -->|lines of one account| M[Model behind LLM_GATEWAY_URL]
  M --> C[Eight checks]
  C -->|problems, once| M
  G -->|fallback| R[Fixed rules] --> C
  L --> C
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, Pydantic, httpx |
| Front end | React 18, TypeScript, Vite |
| Model | An OpenAI-compatible address in `LLM_GATEWAY_URL`, optional |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
npm run build
cd ..
python -m uvicorn fluxtie.main:app --port 8080
```

## Technical details

- **For other agents:** `POST /api/check` takes a ledger, an account and a draft, and returns the same verdict as the page.
- **Model settings:** `LLM_GATEWAY_URL`, and if needed `LLM_MODEL`, `LLM_API_KEY` and `LLM_TIMEOUT`.
- **Privacy:** the server keeps no file and no draft. The work stays in the browser tab and is sent with each request. A connected model receives the lines of the account it writes about.
- **Data:** `source` must say `ACCRUAL`, `REVERSAL` or `BILL` for the accrual rule to work. At most 20,000 lines and 4 MB.
- **Errors in the books:** a duplicate means the same supplier, bill number and amount. An accrual counts as not reversed when a bill with its number and amount is posted. If the lines show such an error, a draft that calls it a normal change is refused.
- **Limits:** expense accounts and two months. A true sentence with an unusual word is refused too.
- **Tests:** the checks are tested on an account worked out by hand, one test breaks a good draft for seven accounts, and `tests/test_holes.py` holds drafts that sound right and must fail.
- **Not included:** sign-in, a link to an accounting system, and a record of who signed.
