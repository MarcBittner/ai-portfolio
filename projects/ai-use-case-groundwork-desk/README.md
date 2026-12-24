# AI Use Case Groundwork Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-use-case-groundwork-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react)](https://react.dev/)

Every department in a healthcare organization wants its AI project first. Most of them wait on the same few data
engineers and on data use agreements nobody has reread. This desk works out which projects the data team can promise,
what to start on Monday, what to stop, and what each other choice would cost.

**Live demo: [ai-use-case-groundwork-desk-demo.tanglement.dev](https://ai-use-case-groundwork-desk-demo.tanglement.dev)**

All programs, agreements and amounts are invented.

![The plan: six of eight requests promised, and the biggest one stopped by an agreement](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-use-case-groundwork-desk/docs/screenshot.png)

## Try it

1. Read the top line: **Promise 6 of 8 requests by week 26**. The biggest request, prior authorization triage, is not in the plan because an agreement forbids it. Press **Open the new version**.
2. Press **Read the agreement**, then **Use these answers in the plan**. **What that changed** lists the effects: triage comes in for week 19, two requests drop out, and a running project is no longer needed.
3. On **Real-time discharge alerts**, press **What it takes**, then **Promise it anyway**. The readmission risk list drops out, and the page says your choice costs $14,077.
4. Press **Undo**. Under **What would help most**, press **Try it** on **One more ML engineer**. Both dropped requests return, for a gain of $316,154 against a cost of $111,800.
5. Open **Note to leadership** for the same decisions as text, and press **Copy note**.

## Screens

| Screen | What it does |
|---|---|
| Plan | The answer for each request, a week-by-week schedule for each person, the Monday list, and what would help most |
| Agreements | Reads an agreement for four uses: reports, running a model, training a model, sending data to a vendor |
| Your data | Takes your own requests, groundwork and team as pasted tables or CSV files, and names each bad row |
| Note to leadership | What to commit to, aim for, stop and ask for, written from the plan |

## How the AI is kept honest

- **The model finds clauses, code reads them.** A quote that is not word for word in the agreement is thrown out. Code then checks whether the clause allows, forbids or asks for approval.
- **The stricter reading wins.** Where the model and the word rules differ, the model can tighten an answer but not loosen it. Where the rules found no clause, the page says that only the model found it.
- **Silence is not permission.** A use the agreement does not mention is planned as a 12-week amendment.
- **A person can overrule it, in writing.** An answer looser than the agreement reads needs a reason of 15 characters or more. The server enforces this, and the reason appears in the note.
- **The page says who read it.** Without a model, or when it fails, word rules read the agreement and the label says so. No model touches the plan or the note.

![Prior authorization comes in, and the page shows what it pushes out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-use-case-groundwork-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: React, holds the workbook] -->|workbook| P[FastAPI: planner]
  P -->|plan and note| B
  B -->|agreement text| A[FastAPI: agreement reader]
  A -->|find the clauses| M[OpenAI-compatible model, optional]
  M -->|quotes| C[Quote and strictness checks] --> B
  B -->|pasted tables| T[FastAPI: table checks] --> B
```

## Stack

| Layer | Choice |
|---|---|
| API and planner | Python 3.11, FastAPI, Pydantic |
| Front end | React 18, TypeScript, Vite |
| AI | Any OpenAI-compatible endpoint, called with httpx |
| Tests | pytest, Vitest, Ruff |

## Run it

Needs Docker.

```bash
docker build -t ai-use-case-groundwork-desk .
docker run -p 8080:8080 ai-use-case-groundwork-desk
# with a model: docker run -p 8080:8080 -e LLM_GATEWAY_URL=http://your-gateway ai-use-case-groundwork-desk
```

## Technical details

- **Privacy:** the server stores nothing. The workbook lives in the visitor's browser and travels with each request. Agreement text goes to the model endpoint only when one is set.
- **Planner:** it hands requests to the team in different orders, places each job with the person who is free first, and keeps the plan worth the most by week 52. Shared groundwork is done once. On small random cases the tests compare it with trying every order.
- **Overrun:** each promise is replayed with all work and waits 25% longer. One that misses its date is marked, and a checkbox plans only what survives.
- **Limits:** up to 12 requests and 40 groundwork lines. The search stops after 12,000 steps, and the page says when that happens. One person does one job at a time, and a job is not split.
- **Word rules:** they read common English contract phrases and can miss unusual ones. This is a planning aid, not legal advice.
- **Tests:** planner results worked out by hand, agreement wording, broken model replies, bad tables, and the guided path through the API.
- **Not included:** sign-in, shared workbooks, part-time people and links to project tools.
