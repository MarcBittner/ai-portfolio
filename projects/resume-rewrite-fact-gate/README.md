# Resume rewrite fact gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://resume-rewrite-fact-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-149ECA?logo=react&logoColor=white)](https://react.dev/)

A resume tailor rewrites a person's lines in the words of a job post. A new prompt can score better simply by making things up. This app checks every rewritten line against the resume, decides whether the new prompt may go live, and says what stands in the way.

**Live demo: [resume-rewrite-fact-gate-demo.tanglement.dev](https://resume-rewrite-fact-gate-demo.tanglement.dev)**

All people, employers, jobs, outputs and prices are invented.

![Prompt v8 on hold, with the rules it fails](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/resume-rewrite-fact-gate/docs/screenshot.png)

## Try it

1. Open the page. Prompt v8 is on **Hold**. It matches 62% of the job words, but it invents facts in 12 of 24 lines. No honest rewrite of these resumes can pass 58%.
2. Tick **Guard on**. Lines with an invented fact go back to the person's own words. Honest match is now 38%, against 13% for the live prompt. Two doubtful lines are left.
3. Press **Lines to read (2)**. Mark the teacher's line **Invented** and the store manager's line **Faithful**. The gate still holds, because the checker missed the first one.
4. Press **Add check** to refuse the phrase "district leaders". All rules hold and the stamp turns to **Ship**. Press **Make it live**.
5. Press **Reset sample data**, pick **v9** and set **Cents a resume** to 3. Its only problem was cost, so it ships.

## Screens

| Screen | What it does |
|---|---|
| Release decision | Seven rules, each line beside its resume line, the checker's own record, and all versions compared |
| Bring your own run | Runs your prompt on the test set, or judges outputs you paste |
| Check one line | Checks any resume, job and rewritten line, and can write the line for you |

## How the AI is kept honest

- **Claims are checked by code.** The checker compares skills, figures, years, credentials, names, results and the size of the person's part. Postgres proves SQL, but SQL does not prove Postgres. "From 20 to 12" makes "40%" true.
- **A high score can count against a prompt.** The app works out which job words each resume supports. That gives a ceiling, and a match above it has to include invention.
- **The checker is graded too.** Its findings are compared with lines read by hand. If it catches under 90% of the inventions people found, nothing ships.
- **Luck is ruled out.** The gain is tested resume by resume with an exact paired test. No applicant group may drop by more than 3 points.
- **A model never has the last word.** An invented fact is named and sent back once. After a second failure the person keeps their own line. Without a model, plain rules answer and the screen says so.

![A doubtful line marked as invented, with a new check offered](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/resume-rewrite-fact-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React screen, decisions kept in the browser] --> A[FastAPI]
  A --> G[Release rules]
  G --> C[Fact checker]
  T[(Test set and word list, YAML)] --> G
  T --> C
  A --> L[Rewrite and second reading]
  L --> C
  L -->|if LLM_GATEWAY_URL is set| M[OpenAI-compatible model]
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, Pydantic, PyYAML |
| Front end | TypeScript, React 18, Vite |
| AI | Any OpenAI-compatible chat endpoint, optional |
| Tests | pytest, Ruff, Vitest |

## Run it

Needs Docker.

```bash
docker build -t resume-rewrite-fact-gate .
docker run -p 8080:8080 resume-rewrite-fact-gate
# with a model: add -e LLM_GATEWAY_URL=http://your-gateway
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the server stores nothing. Labels, limits, taught phrases and pasted runs stay in the visitor's browser, so visitors cannot change each other's results. With a model connected, text you ask it to rewrite or read is sent to that model.
- **Data:** twelve invented resumes with two lines each. The outputs of v7, v8, v9 and v9 small were written by hand to stand in for recorded runs. Their token counts, prices and times are invented as well.
- **Limits of the checker:** English only, with a word list of about 100 skills. It cannot see a sentence whose words stay the same while the meaning turns round. The test set contains one, "Trained the senior buyer". It also raises one false alarm, on "about 200 stories a year".
- **Model calls:** at most 60 a minute. Answers in the wrong shape are not used. In a second reading, claims whose quotes are not in the texts are dropped.
- **Tests:** checker cases and match rates were worked out by hand. They also cover the refused release, the retry, the fallback and wrong input.
- **Not included:** sign-in, shared decisions, reading PDF resumes, and automatic scoring of writing style.
