# ICHRA rule change gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ichra-rule-change-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

With an ICHRA, an employer gives staff an allowance to buy their own health plan. Code decides
who is told that the offer is affordable. An AI-written change to that code can pass its own
tests and still give real people a wrong answer. This app replays each change on a whole
census, names every person it gets wrong, and says whether it may ship.

**Live demo: [ichra-rule-change-gate-demo.tanglement.dev](https://ichra-rule-change-gate-demo.tanglement.dev)**

All people, employers and premiums are invented.

![The first change on hold, with the people it moves](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ichra-rule-change-gate/docs/screenshot.png)

## Try it

1. Open **Rate of pay test for hourly**. All 5 of its own tests pass, yet it is on **Hold**: 57 of 196 people change, and 7 would be told their offer is affordable when it fails the test.
2. The worst case is already open. Read the sum: hourly pay counts for 130 hours a month, and the change used a 40 hour week. Press **Keep as a test**. The new test fails.
3. Press **Edit code**, replace `(40 * 52) / 12` with `130`, and press **Replay**. The verdict turns to **Ship**, the kept test passes, and 50 people still change as described.
4. Press **Sign off and download** for a decision record with the counts, the kept test and a fingerprint of the code.
5. Open **Tidy the payroll split**. Nobody on the census moves, but edge cases break. Press **Suggest a repair**, then **Use this code**.

## What it does

| Part | What it does |
|---|---|
| Changes | Four proposed changes, each with its verdict: Ship, Hold, Not proven or Does not run |
| Who this change moves | One square for each person, by employer class, plus edge cases such as a plan cheaper than the allowance |
| Person | Today's quote beside the proposed one, the broken rule with its source, and the limits worked out separately |
| This change may touch | The scope the author declared. Anyone who changes outside it holds the change |
| The change | The diff, and an editor for your own version |
| Tests | The author's tests, and the ones you keep |
| Edit the census | Edit, paste or open a CSV of up to 5,000 people. |

## How the AI is kept honest

- **The rules are written twice.** The rule book has its own percentages, poverty lines and formulas. It shares none with the code under review, so one wrong table cannot hide in both.
- **Changed is not the same as wrong.** The author declares who may change and in what. A legal change that reaches others is held too.
- **Doing nothing is not a pass.** If a change should move people and moves nobody, the verdict is **Not proven**.
- **A model's repair is replayed first.** You can only use it when the replay says **Ship**. Otherwise it is refused with the reason, and a rule-based answer takes over.
- **It works without a model.** The rule-based answer looks for the smallest part of the change to undo. The screen says which of the two you are reading.

![A change that moves nobody on the census but breaks edge cases](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ichra-rule-change-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  C[Code under review] --> W[Web worker]
  P[Census and edge cases] --> W
  W -->|today's and proposed quotes| J[Rule book and scope check]
  J --> V[Verdict and decision record]
  J -->|problems without ids| A[FastAPI /api/repair]
  A --> M[Language model]
  M -->|repaired code| W
```

## Stack

| Layer | Choice |
|---|---|
| Rules and screen | TypeScript, React 18, Vite |
| Running edited code | Sucrase, in a web worker |
| Server | Python 3.11, FastAPI, httpx |
| Tests | Vitest and pytest |

## Run it

Needs Docker.

```sh
docker build -t ichra-rule-change-gate .
docker run -p 8080:8080 ichra-rule-change-gate
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible address to connect a model. `LLM_MODEL` and `LLM_TIMEOUT` are optional.

## Technical details

- **Privacy:** the census and your edits stay in the browser and are gone after a reload. Only **Suggest a repair** sends anything: the code, the author's note and the listed problems, with amounts but no ids. The server stores nothing and asks the model at most 12 times a minute.
- **Running code:** every replay gets a new worker and is stopped after 4 seconds. The page may only contact its own server. Each person is quoted again in reverse order to catch answers that depend on what ran before.
- **Rules checked:** affordability by poverty line and rate of pay, the 3 to 1 age limit, same terms within a class, the amount in the notice, payroll tax treatment for on-Exchange plans, and a premium split that adds up.
- **Figures:** required contribution of 9.02, 9.96 and 10.22 percent for plan years 2025 to 2027.
- **Money at risk** is an upper limit. It assumes a large employer and a tax credit claim by each person.
- **Tests:** limits worked out by hand, one cent on each side of a limit, each sample change broken and repaired, endless loops, and a model that fails or returns wrong code.
- **Not included:** the W-2 safe harbor, minimum class sizes, the look-back month, carrier data and sign-in. This is not legal advice.
