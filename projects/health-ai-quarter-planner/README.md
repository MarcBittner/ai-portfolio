# Which AI Work Starts This Quarter

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://health-ai-quarter-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A health data team has more AI ideas than people, and each source of data comes with an agreement that limits its use.
If those limits are read only at the final review, the build is already paid for. This app reads the agreements
first, then works out which AI work to start, hold or stop this quarter, and why.

**Live demo: [health-ai-quarter-planner-demo.tanglement.dev](https://health-ai-quarter-planner-demo.tanglement.dev)**

All agencies, agreements, projects and figures are invented.

![The quarter plan with a decision for each piece of AI work](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/health-ai-quarter-planner/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The plan goes ahead with 5 of 10 pieces of work, worth $1.48m. The same list worked from the top delivers $570k.
2. Press **Open the request**. **Authorization request summaries for nurses** waits for two answers from a state agency, each with the clause behind it.
3. Under the clause about an outside vendor, press **Request refused**. The work stops, **High-need members across both programs** comes in, and **What your change did** explains each move.
4. Under **Ways out**, press **Use this design**. The model now runs in the team's own cloud, the work is back, and the plan rises from $1.36m to $1.39m.
5. Open **High-need members across both programs** and press **Force it in** to see what it pushes out.

## Screens

| Screen | What it does |
|---|---|
| Monday plan | A decision and a timeline for each piece of work, who is busy each week, what one more person would add, the requests to send today, a note for the steering committee |
| Agreements | Turns pasted agreement text into terms, each beside the sentence it came from |
| Your numbers | The work list as a sheet you can paste over, the team, time away, planning guesses, and the whole plan as a file |

## How the AI is kept honest

- **A quote or nothing.** A model may read the agreement, but each answer must copy its words from the text. An answer whose quote is not there is thrown away, and the screen says so. The check proves the quote is real, not that the model understood it.
- **The stricter reading wins.** Plain rules read the same text. Where the two differ, the stricter answer is set and the line is marked for a person. A permission that only the model sees is shown but not applied. Both can miss a clause.
- **It works without a model.** With no model, or a failed one, the plain rules answer alone, and the screen names which one read the text.
- **The model does not plan.** Decisions, dates and money come from code. Silence on training, vendors, location or linking counts as "ask the owner". The effort and value figures are yours, not checked.
- **Limits follow the data.** A table built from other tables carries the limits of their sources. People from two sources are not linked in a table before the owner's yes is due. This holds only for tables listed in the plan.

![A refused request, the new plan and the way out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/health-ai-quarter-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React screen, holds the visitor's plan] -->|whole plan| A[FastAPI]
  A --> R[Agreement rules] --> P[Planner]
  P --> B
  B -->|agreement text| T[Reader: plain rules]
  T --> C[Quote check, stricter answer]
  M[Model, optional] --> C
  C --> B
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, Pydantic |
| Front end | React 18, TypeScript, Vite |
| Data | None stored. Each request carries the whole plan |
| AI | A chat completions gateway that needs no key and picks the model, optional |
| Tests | pytest, Ruff, Vitest |

## Run it

Needs Docker.

```bash
docker build -t health-ai-quarter-planner .
docker run -p 8080:8080 health-ai-quarter-planner
# optional: add -e LLM_GATEWAY_URL=https://your-gateway
```

Then open `http://localhost:8080`.

## Technical details

- **Planner:** it ranks the combinations of allowed work by value plus avoided penalty, and takes the first one it can schedule. A schedule places tables, builds and checks by role and week, at most two people of a role on one piece. When the search budget runs out, the screen says a better plan may exist.
- **Comparison:** "worked from the top" means running work first, then highest worth, with agreements read only at the final check. Wasted weeks count only inside the quarter.
- **Waiting:** a vendor or training approval holds the build. A purpose or linking approval also holds the tables. A renewal holds the launch, and work stops between the end date and the answer.
- **Privacy:** the plan lives in the browser tab. The server writes no files, but keeps up to 64 recent plans in memory. Agreement text goes to the model address only when one is set.
- **Limits:** 12 pieces of work, 20 agreements of up to 60,000 characters, 40 tables, 13 weeks, 1 MB per request, 20 model readings a minute.
- **Tests:** plans are checked against cases worked out by hand, and against a brute-force search on 40 random portfolios.
- **Not included:** sign-in, saving on the server and links to other systems. The plain rules know common wording only. This is a planning aid, not legal advice.
