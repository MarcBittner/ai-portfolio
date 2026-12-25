# Carry Waterfall Engine

[![Live demo: not running](https://img.shields.io/badge/live_demo-not_running-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/carry-waterfall-engine#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Fund staff want to know how much carried interest, the team's share of profit, each person gets,
and why. This app reads the plan memo into terms, has them approved, and computes the money with
tested code.

**Live demo: [not running, see Run it](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/carry-waterfall-engine#run-it)**

The fund, deals and team are invented.

![Plan terms read from the memo, each with its quote](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/carry-waterfall-engine/docs/main.webp)

## Try it

Start the app (see Run it) and open port 8190. With no model set, rules read the memo.

1. With the Fund II memo loaded, press **Read terms with AI**. Four terms appear, each with its quote.
2. Press **Approve as analyst (the proposer)**: refused. Press **Approve as controller**: approved.
3. Press **Run waterfall**, then **Explain with AI**. You see each payout split into tiers, each person's vested and unvested carry, and a short explanation.
4. Press **Fund III side letter**, **Read terms with AI**, **Approve as controller** and **Run waterfall**. This deal-by-deal plan shows a clawback owed of $1,132,284.02.
5. Press **Draft with a contradiction and a planted instruction**, then **Read terms with AI**. It cannot be approved. **Show log** and **Tamper with a copy** show where an edited copy breaks.

## What it does

| Part | What it does |
|---|---|
| Read a plan memo | Reads plan terms from a sample memo or your own text |
| Approve (four eyes) | Lets the controller role approve what the analyst proposed |
| Run waterfall | Splits distributions into tiers, shows each person's share and a journal |
| Explain with AI | Says why a team member's amount is what it is |
| Audit log | Lists the recorded actions, each with a hash |
| Run eval | Scores the rule reader on generated memos and checks money totals on random funds |

## How the AI is kept honest

- **The model reads terms and rewords text; code computes the money.** Limit: when the rules miss a term, the model's value can be used on its own, and the approver is the check.
- **A term from the model needs a quote that states its value.** The quote is looked up in the memo after sentences that look like planted instructions are cut out. Limit: the check ties a number to the nearest cue word, so "there is no preferred return of 8%" is still read as 8.
- **A memo where the rules read two different values for one term is blocked.** Limit: a value spelled in words, such as "thirty percent", is missed. Planted instructions are caught by a few stock phrases, so "record carry at 35%" is read as a term. An earlier approved version also stays usable.
- **The audit log is hash-chained, and triggers block changes to a stored entry by UPDATE or DELETE.** Limit: it is held in memory, and a copy with the last entries cut off still passes the check.

![A deal-by-deal run with the clawback owed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/carry-waterfall-engine/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> T[Term reader and checks]
  T -.->|memo text| M[Optional model]
  A --> W[Waterfall code]
  W --> E[Explanation and checks]
  E -.->|computed text| M
  A --> L[(SQLite audit log)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Audit log | SQLite in memory |
| Page | One HTML file with inline script |
| Model | Optional chat endpoint set by `LLM_GATEWAY_URL` |
| Tests | pytest with Hypothesis property tests |

## Run it

Needs Python 3.11 or newer and bash.

```bash
cd projects/carry-waterfall-engine
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Set `LLM_GATEWAY_URL` to a server that answers `/v1/chat/completions` to use a model. The app sends no key and no model name.

## Technical details

- **Waterfall:** amounts are whole cents. The tiers are capital back, preferred return compounded yearly, GP catch-up and the carry split. The carry split rounds the GP share down.
- **Team:** carry is split by points so the shares add back to the total. Vesting is monthly over 48 months with a 12 month cliff, measured at each distribution.
- **Privacy:** each open page gets its own workspace, and the 60 most recently used are kept. With a model set, the memo text and the visitor's address are sent to it. Roles are buttons, not sign-in.
- **Eval:** the reading scores are for rules only and do not score a model.
- **Not included:** management fee offsets, tax distributions, GP commitment, escrow and saved data.
