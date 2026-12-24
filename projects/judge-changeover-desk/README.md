# Judge Changeover Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://judge-changeover-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Next.js 16](https://img.shields.io/badge/Next.js-16-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Some products use a language model as a judge: it scores how well people work with AI. When that
model is replaced, scores move even if nobody's work did. A leader then reads "up 11 points" and
believes it. This desk is for the engineer who has to let the new judge in. It separates the
people from the judge and decides, skill by skill, what may be published.

**Live demo: [judge-changeover-desk-demo.tanglement.dev](https://judge-changeover-desk-demo.tanglement.dev)**

All customers, people and scores are invented.

![The decision for each skill, with the leader page split into the judge's part and the people's part](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/judge-changeover-desk/docs/screenshot.png)

## Try it

1. Press **Try v4 everywhere, on a copy**. 13 of 27 lines on leader pages would tell the wrong story, and 41 of 270 private coaching messages would switch.
2. Press **Release what is ready**. Six skills go out, some of them put back on the old judge's scale. 17 of 18 lines say what v3 would have said, and the page names the one that differs.
3. Open **Score the history again**. Tick **The scoring service times out on the way** and press **Score the old weeks with v4**. The run stops at 40 of 208 and the leader page does not move.
4. Press the button again. Only the 168 missing scores are asked for. Then press **Release this skill**. One customer has deleted its old transcripts, so it gets a new series.
5. Press **Write the note to** that customer's leaders. The line below the note says whether a model or fixed wording wrote it.

## What it does

| Part | What it does |
|---|---|
| What v4 may publish | One decision for each skill and kind of work |
| Why | The checks behind a decision, with their numbers |
| What the leader pages say | Each customer's line with v4 unchanged and with this decision |
| The same sessions under both judges | One dot for each session that both judges scored |
| Use your own scores | The same decisions on a CSV table you paste or open |

## How the AI is kept honest

- **Agreement with people comes first.** Human raters set pairs of sessions apart. If v4 orders those pairs clearly worse than v3, the desk keeps v3 for that skill. A small loss can pass. With fewer than eight rated people nothing is released.
- **A bridge is tested on people it was not fitted on.** A straight line puts v4 back on v3's scale. It must hold for low, middle and high scores and each customer, within your limit. A scale that bends fails here.
- **A page does not mix two judges by accident.** Scores from an unfinished run are counted and shown, but not used until the last one is in.
- **The plan is checked against scores it did not see.** The sample holds back v3's scores for the two released weeks. In 200 other generated samples 95% of released lines matched them and none was reversed. Lines kept on v3 are not counted. With v4 unchanged, 45% matched.
- **The model words the note, code checks it.** A draft is refused if it changes the result, adds a number, names a person's ID or claims a rise the scores do not support. The word lists are English and finite, so an unusual phrase can pass.

![A skill whose scale bends, released after its history was scored again; one customer starts a new series](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/judge-changeover-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: scores, runs, releases] -->|whole state| A[FastAPI]
  A --> R[Decision rules]
  A --> S[Scoring service, simulated]
  S -->|batches of 40| R
  R --> L[Leader lines]
  L --> N[Note]
  M[Language model, optional] --> N
  N -->|checked draft or fixed wording| B
```

## Stack

| Layer | Choice |
|---|---|
| Screen | TypeScript, Next.js 16 as a static export, React 19, SVG charts without a library |
| Server | Python 3.11, FastAPI, Pydantic |
| Model | Optional: a chat completions address in `LLM_GATEWAY_URL`, called with httpx |
| Tests | pytest, Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/judge-changeover-desk
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
npm run build
cd ..
uvicorn changeover.main:app --app-dir src --port 8080
```

Then open http://localhost:8080. `LLM_MODEL` and `LLM_API_KEY` are optional.

## Technical details

- **Privacy:** the server keeps no scores. Your browser holds the state and sends it with each request, so a restart loses nothing. The model gets one result line, not a table.
- **Small groups:** a line about fewer than five people is hidden.
- **Statistics:** two sessions of one person count as one person. Ranges are 95% t intervals over people, and include the bridge's own uncertainty.
- **Limits:** the bridge is a straight line. A match with v3 means the series goes on, not that v3 was right. After a history is scored again, the coaching cut-off must be set again by hand.
- **Table size:** 6,000 scores, 50 customers and 1 MB at a time.
- **Not included:** sign-in, a database, a live judge. Your own table gets a list of missing scores to download instead of a run. Fill them in and paste the table again.
