# Staff App Production Intake

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://staff-app-production-intake-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

People in sales, finance and support now build their own work apps with AI assistants, and then ask for them to go
into production. This desk is for the person who decides which ones the engineers take on. It reads the code, compares it with the intake
form, and works out which apps to take, send back, turn down or switch off today.

**Live demo: [staff-app-production-intake-demo.tanglement.dev](https://staff-app-production-intake-demo.tanglement.dev)**

All apps, people, hosts and numbers are invented.

![The decisions screen with one app to switch off and the plan for this cycle](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/staff-app-production-intake/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. Nine apps want to go into production and there is room for three. In the red box for **Renewal mailer**, press **Open the evidence**. The form says tier 1, the code shows tier 3.
2. Press **The builder sent fixes: check the second version**. The builder says 7 points are fixed. The code confirms 2. The new approval step is a fixed value.
3. Press **Check the third version**. All 5 claims hold. The app drops to tier 2, joins the plan, and four other decisions move. A yellow box lists them.
4. On **QA-1**, press **Accept the risk for now**, say what protects people instead, and press **Accept the risk**. The ten hours move to later, so **Clause finder** fits again. Choose **Department head** first to read a refusal.
5. Go to **Decisions** and press **Move 30 days on** twice. The accepted risks run out, the hours come back, and the plan changes.

## Screens

| Screen | What it does |
|---|---|
| Decisions | What to switch off, the plan inside three limits, the reason for each app, and the accepted risks |
| App page | Form against code, the tier, the checks, the source, and a note to the builder |
| Check an app | Takes your own code, pasted or as a .py or .zip file, and adds it to the plan |
| Rules | Tiers, checks, approved hosts and what an hour is worth |

## How the AI is kept honest

- **A claimed fix is checked in the code, for the shapes the checker knows.** It follows values across files. A key kept as a fallback value, an approval fixed in the code, or a test without a call to the app stays open. It can miss an unusual shape.
- **What was not read stays open, from tier 1 up.** Source files in other languages, a syntax error, or a library the checker does not know become open checks of their own.
- **An accepted risk is narrow, but nobody signs in to give it.** It has a role of high enough rank, an end date and a list of the findings it covers. A new finding opens the check again. So does a tier that needs a higher rank.
- **The model only words the note, and code checks names and numbers, not tone.** It gets the app's name and the findings, not the source. Code rejects a draft that leaves out an open check, adds a number or uses common words for approval.
- **It works without a model, in plainer words.** Fixed rules then write the note, and the screen says so.

![A builder's claims next to what the code shows](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/staff-app-production-intake/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React screens, work kept in the browser] -->|whole state| A[FastAPI]
  A --> S[scan.py: reads the code]
  S --> P[policy.py: tier, checks, risks, worth]
  P --> C[plan.py: best fit in three limits]
  C --> B
  P --> N[note.py: note and its checks]
  N -.->|findings only| M[Language model, optional]
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI, Pydantic, the standard `ast` module |
| Screens | TypeScript, React 18, Vite |
| Model | Any OpenAI-compatible endpoint, called with httpx |
| Tests | pytest, Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd web && npm ci && npm run build && cd ..
pip install -e ".[dev]"
pytest -q
python -m uvicorn appintake.main:app --port 8080
```

## Technical details

- **Privacy:** the server keeps nothing between requests. Your changes stay in your browser, so visitors do not affect each other and a server restart does not lose them. Code you hand in is sent with each request. The server parses it, and does not run or store it.
- **The plan:** it picks the highest first-year worth that fits engineer hours, security review hours and monthly support hours. Savings nobody measured count for half.
- **Model:** set `LLM_GATEWAY_URL`, and if needed `LLM_MODEL` and `LLM_API_KEY`. Calls are limited to 20 a minute for all visitors.
- **Limits:** only Python is followed. Other files are only searched for keys. "Passed" means the checker found nothing against it. It can miss things, so it does not replace a security review. Hours for each check are set by hand.
- **Data:** eleven sample apps with real source text in `src/appintake/samples`. Your own: up to four apps of 40 files and 200 KB each.
- **Tests:** small programs and sums worked out by hand.
- **Not included:** sign-in, a link to a code host, deployment, and proof that an approver is who they say.
