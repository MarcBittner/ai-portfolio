# Learning Sign-off Handover Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://learning-signoff-handover-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A learning team starts to draft courses with AI. Work gets faster, and someone has to decide which team leads may sign it off without a second reader. Hand over too early and flawed courses go out. Hand over too late and one person reads everything. This desk decides from evidence, and plans that person's hours for the week.

**Live demo: [learning-signoff-handover-desk-demo.tanglement.dev](https://learning-signoff-handover-desk-demo.tanglement.dev)**

All groups, courses and figures are invented.

![The week: which team leads can sign off alone, and where the reading hours go](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/learning-signoff-handover-desk/docs/screenshot.png)

## Try it

1. On **This week**, press **Open LX-405**. It is a sample from a lead who signs off alone. Press **Read this piece**, then **Keep** on the three findings.
2. Press **Record my read**. The lead had missed two critical flaws, so the stage goes from *Signs off alone* to *Hold*. Four pieces no longer fit in your hours and wait.
3. Press **Open LX-424**, then **Read this piece**, **Keep** and **Record my read**. This lead had caught the invented source. The hold ends, the lead can read for others, and only one piece waits.
4. Move **Kept for coaching leads** to 0. Nothing waits this week, and no lead gets coached.
5. On **Check a document**, press **Read this document**. Add the line `A3 (O3). Role play the close with a colleague` under the last assessment item and read again. One finding is gone.

## Screens

| Screen | What it does |
|---|---|
| This week | The decision for each team lead and stage, the evidence behind it, your reading and coaching plan, and what to stop |
| Second read | Findings beside the text. You keep or drop each one before it counts |
| Practice piece | A sound document with two planted flaws and an answer key, aimed at what that lead misses |
| Check a document | Reads any text you paste against the same standard |
| Your log and standard | Loads your own review log as CSV, and lets you choose which flaws are critical |

## How the AI is kept honest

- **One critical miss outweighs a good average.** If a lead passed a critical flaw in the last four double reads, the stage is on hold. Speed is shown with rework counted, and it never earns a sign-off.
- **Agreement is not proof.** A lead who has only seen sound work is *Unproven*. A lead who sends everything back is *Paired*, because at least 70% of flags must be real.
- **Second reads are blind.** The screen hides the lead's notes until yours are recorded. A fixed 1-in-5 draw picks the samples, so nobody chooses them.
- **A model can add a finding, never remove one.** Its quote must be in the document word for word. If it disagrees with something the rules counted, such as an untested objective, it is thrown away and listed with the reason.
- **The screen says who read.** Without a model, or when it fails, the rules read alone and the label says so. What the rules cannot find is listed as not checked, never as passed.

![A second read, with each finding tied to a sentence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/learning-signoff-handover-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, log kept in the browser tab] -->|log and settings| A[FastAPI]
  A --> E[Sign-off rule and hours plan]
  A --> R[Document rules]
  R -->|if LLM_GATEWAY_URL is set| M[Language model]
  M -->|findings| C[Quote and count checks]
  R --> C --> B
  E --> B
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, Pydantic |
| Front end | TypeScript, React 18, Vite |
| AI | Any OpenAI-compatible endpoint, optional |
| Tests | pytest, Vitest |

## Run it

Needs Docker.

```bash
docker build -t learning-signoff-handover-desk .
docker run -p 8080:8080 learning-signoff-handover-desk
```

Add `-e LLM_GATEWAY_URL=https://your-endpoint` to connect a model.

## Technical details

- **Privacy:** the server stores nothing. The log lives in the browser tab, so visitors cannot see or change each other's work, and a restart loses nothing. With a model connected, the text of a piece and the visitor's network address go to that endpoint.
- **The rule:** eight weeks of double reads, at least four of them, at least two flaws met, 80% caught. The catch rate is a slider. The other numbers are constants in `engine.py`.
- **The plan:** samples come first, then early stages, because a flaw in the analysis is built into all that follows. Released leads read only *Paired* work, and only at a stage they are released for.
- **Limits:** 2,000 rows and 40 groups per log, 20,000 characters per document. The document rules look for English headings and numbered objectives. Reading times per stage are fixed. The thresholds are a starting point, not a validated instrument.
- **Tests:** the rule and the plan against cases worked out by hand, every pair of planted flaws at every stage, bad model answers, and the guided path through the API.
- **Not included:** sign-in, a shared team log, connections to a learning platform.
