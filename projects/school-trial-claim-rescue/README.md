# School trial claim rescue

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://school-trial-claim-rescue-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A research team tests an AI learning tool in schools. By winter some schools have left, the vendor has
changed the tool, and comparison students use a chatbot. This page shows the lead researcher which
promises to the funder the trial can still keep, and which repairs are worth the money.

**Live demo: [school-trial-claim-rescue-demo.tanglement.dev](https://school-trial-claim-rescue-demo.tanglement.dev)**

The trial, schools, students, costs and effects are invented.

![Four promises to the funder, two of them lost, beside the list of repairs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/school-trial-claim-rescue/docs/screenshot.png)

## Try it

1. Read **What you promised the funder**. Two promises are lost and two hold with limits. Press **Why** on one to see its numbers.
2. Press **Try the tempting fix: drop the weak schools**. The chance to find the effect rises from 52% to 64%, for free. Each promise turns to **Lost**, because the groups no longer start alike.
3. Press **Find the best repairs for** $60,000. The main result now stands, at a cost of $57,000. **Why these repairs** says what each purchase saves and what $15,000 more would add.
4. Under **Assumptions and costs**, choose **Optimistic: schools left for other reasons** and search again. One school fewer needs testing.
5. Press **Write the note**. You get a note to the funder, with a line saying whether a model worded it.

## What it does

| Part | What it does |
|---|---|
| Since schools were assigned | Counts what went wrong, from the student file |
| What you promised the funder | Four promises, each with its status and the words to use now |
| Repairs | Testing schools that left, coaching, older test scores, holding the tool version, leaving schools out |
| Would an evidence review still accept it? | Plots school losses against the federal limit |
| Could the trial still find the effect? | The chance of a significant result: as proposed, today, and with repairs |
| Use your own trial | Reads a CSV file with one row per student |

## How the AI is kept honest

- **The model only rewords.** Statuses, numbers and advice are computed in `web/src/engine.ts` and `web/src/advise.ts` before a model is asked. The limit: it sees the finished sentences, not the data behind them.
- **Code checks the draft before you see it.** In each paragraph the numbers must match the original, a lost promise must read "cannot keep", and words such as "proves" are refused. The limit: these are word checks. Two numbers could swap places, and a false sentence without a number could pass.
- **The page says who wrote the note.** With no model, a failed call or a refused draft, you get the rule-based text and the reason. The limit: it does not name the model.
- **Leaving schools out is not advised.** The search skips it, and the rating is capped when you do it by hand. The limit: the page cannot see a reason from before assignment that would make it fair.

![After the search: the main result stands, with the reason for each repair](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/school-trial-claim-rescue/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[Student file] --> B[React page]
  B --> E[engine.ts: losses, power, claims]
  E --> A[advise.ts: compares repair plans]
  B -->|finished sentences only| N[FastAPI: note.py]
  N -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page and statistics | TypeScript, React 19, Vite |
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic |
| AI | Optional gateway, `LLM_GATEWAY_URL` |
| Tests | Vitest, pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/school-trial-claim-rescue
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm test
npm run build
cd ..
pytest
uvicorn claimrescue.main:app --app-dir src --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the student file is read in the browser and not uploaded. The note request carries totals and sentences, no school or student names. Real student records fall under FERPA and the district's data agreement.
- **Method:** schools are the unit of assignment, compared within districts. Power uses a shifted t distribution. The share of variance between schools is estimated from the fall scores.
- **Federal limits:** the loss table follows the What Works Clearinghouse standards. It was typed in and not compared with the published file. A test shows that its rows from 4% and 6% loss up agree with the bias model behind it.
- **Tests:** losses, standard error, variance share, version share and expected effect are checked against cases worked out by hand.
- **Assumptions:** use so far continues until spring, both tool versions work equally well, and each repair succeeds.
- **Left out:** students who join late, spring results and effect estimates. The choice is made before results exist, so they cannot sway it.
- **Main choice:** the statistics run in the browser, not on the server. That keeps student data local. The price is that no one else can open your trial.
- **At ten times the size:** the plan search would move to a background worker in the browser. A file may have 50,000 rows.
