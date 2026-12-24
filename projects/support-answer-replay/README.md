# Support Answer Replay

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://support-answer-replay-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A support team keeps thousands of written how-to answers, and the app they describe changes every few weeks. Some answers
become wrong and nobody knows which. This tool carries out every answer on a map of the new build, shows where each one
really ends, drafts new steps for a person to approve, and gives AI assistants only what works on the customer's build.

**Live demo: [support-answer-replay-demo.tanglement.dev](https://support-answer-replay-demo.tanglement.dev)**

The phone company, its app and its customers are invented.

![The list of broken answers, and a phone that ends in the wrong place](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/support-answer-replay/docs/main.webp)

## Try it

**3-minute tour** walks the whole path. By hand:

1. Press the first button, "Replay 24 answers on build 8.4". Two answers are under **Does something else**, although every control they name is still in the app.
2. Open "Lost phone: stop all calls and texts". The phone follows the old steps and ends on "Mobile data paused". Press **Find a route that works**: the new steps go through **Security** and **Suspend service**.
3. Press **Publish build 8.4.1**, then **Approve**. It is refused, because the steps were checked on 8.4.0. Press **Replay and draft again**, then **Approve**.
4. Open **Ask as an assistant**, choose **App build** 8.4.1 and press **Send**. The question about a stolen phone gets the approved steps with their evidence. Choose 8.4.0: no verified answer, and a new line under **Gaps**.
5. Type "I want my voicemails as text" and press **Send**. One question comes back: which plan is this customer on?

## Screens

| Screen | What it does |
|---|---|
| Replay | Answers grouped by what became of them, a phone that carries out the chosen one, and repairs to approve |
| Ask as an assistant | The MCP tool as a form, with the raw call and the questions nobody could answer |
| Your own app | Checks your map and answers, or one screen from a real Android phone |
| Test questions | Asks invented questions with known answers and counts the wrong replies first |

## Why it is built this way

- **The checker has no model and no agent.** Whether steps reach a goal on a map has an exact answer, and it must be the same twice. Comparing words is not enough: on the sample library it passes 7 of the 10 answers that need attention.
- **The search is not trusted.** One piece of code finds a new route. Separate code carries out the finished text and checks the goal and what else it changed. A shorter route that also wipes saved networks is refused, and the page shows it.
- **An approval belongs to one build and one text.** A waiting repair keeps a hash of both. If either changed, the approval is refused and the repair stays open.
- **No answer is a normal reply.** If the best match is broken on this build, the next one in the list is not served in its place.

![An approval that is refused because a newer build came out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/support-answer-replay/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Page] --> A[FastAPI]
  M[MCP client] --> T[MCP tools]
  A --> T
  A --> R[Repair flow, waits for a person]
  T --> Q[Question flow, waits for the customer]
  R --> S[Route search] --> E[Replay code]
  Q --> D[(SQLite: maps, versions, evidence, gaps)]
  E --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic |
| Flows | LangGraph, with checkpoints in SQLite |
| Assistants | The official MCP Python SDK, streamable HTTP at `/mcp` |
| Search | SQLite FTS5, which matches words and not meaning |
| Page | React, TypeScript, Vite |
| Tests | pytest, Hypothesis, Vitest |

## Run it

Needs Docker. Then open port 8080.

```bash
docker build -t support-answer-replay .
docker run -p 8080:8080 support-answer-replay
```

The same check in a release pipeline, after `pip install .`:

```bash
answer-replay check --map new.json --answers answers/ --fail-on wrong-result,not-possible
```

It exits with 1 when an answer has a listed verdict, and with 2 when a file could not be read. The [file formats](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/support-answer-replay/src/answer_replay/data/format.md) are short.

## Technical details

- **Visitors:** each one works on an own copy. The newest 40 are kept, and a restart clears them. Files you check are not stored.
- **MCP:** `/mcp` reads the untouched sample library. The address under **Your own app** reads your copy. No tool can approve. Set `PUBLIC_HOSTS` to the host it runs behind, or the SDK refuses the request.
- **Measured:** on 30 questions the search was not adjusted on, 3 wrong, 5 declined, 4 asked first, 18 right. The questions and answers have one author, so real customers would do worse.
- **Model:** off in the live demo. With `MODEL_GATEWAY_URL` set, a model may pick one of five answers and word a repair. Code rejects any other id, and any wording that drops, adds or reorders a control.
- **Tests:** hand-written verdicts for every answer on two builds, random maps where search and replay check each other, stale and simultaneous approvals, and the real MCP client over HTTP.
- **Not included:** sign-in, exploring an app to draw its map, and embedding search. A verdict is only as right as the map. [Questions and answers](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/support-answer-replay/docs/QUESTIONS.md) has more.
