# Real gain or noise

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://real-gain-or-noise-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A team tests rules, a small trained model, one AI call and an AI agent on the same client task.
The agent has the best score. This app checks whether that score can be trusted, then says which
approach to build, and what is still not proven.

**Live demo: [real-gain-or-noise-demo.tanglement.dev](https://real-gain-or-noise-demo.tanglement.dev)**

The client task, the suppliers, the messages and the run log are invented.

![Four approaches after all four checks, with the picked one marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/real-gain-or-noise/docs/screenshot.png)

## Try it

1. Read the top: **Agent with tools** leads with 97.7%. Press **Run check 1: count the runs that crashed**. 33 agent runs timed out and were never scored. The agent drops to 90.6% and loses the lead.
2. Press the same button for check 2. It shows 18 test messages next to the tuning example they copy. Check 3 stops counting repeats as separate evidence, and the critical limit turns to "not proven".
3. Run check 4. The advice reads **Pilot: Single model call, with a person checking**, and says 48 more clean cases would settle the open limit.
4. Under **What goes wrong, from the traces**, press **Try as fixed** beside "look up supplier: timed out". The agent rises to 97.5%, yet the advice stays: at €6 a mistake, the gain does not pay for the agent.
5. Set **A wrong answer costs** to 200. Now the fixed agent wins. Press **Back to the real log**, then **Write the note** for a client text.

## What it does

| Part | What it does |
|---|---|
| Four checks on the test | Each can be switched on or off, and shows the runs or messages it acted on |
| Share of cases right | Score, likely range, and the score the log gave, for each approach |
| Limits | Marks score, critical mistakes and time as met, not proven or missed |
| Why not the others? | Cost and score gap to the pick, and how many more suppliers would prove a lead |
| What goes wrong, from the traces | Groups failed runs by the first step that failed |
| Use your own run log | Judges a pasted or loaded CSV by the same rules |

## How the AI is kept honest

- **The advice comes from fixed rules, not from a model.** `judge.py` picks the simplest approach within the limits, unless another is proven cheaper. The limit: "simplest" is the order of the run log, which a person decides.
- **A lead has to hold across suppliers.** Costs are compared case by case, and cases of one supplier are taken together. The bar is stricter because several pairs are compared. The limit: under 10 suppliers it proves nothing, and the range assumes suppliers were picked at random.
- **Zero critical mistakes is not read as none.** With 0 in 135 cases, the true share could still be 2.7%. The limit: this sum treats cases as independent, so with a few large suppliers it is too kind.
- **A model may word the client note, and code checks it.** A note with a number that is not in the result, a guarantee, or no mention of the pick is replaced by the fixed text. The page says who wrote it. The limit: the check reads numbers and words, not meaning.

![The agent with its timeouts counted as fixed, and the advice unchanged](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/real-gain-or-noise/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|run log, limits, prices| A[FastAPI]
  A --> P[parse.py: CSV with line faults]
  P --> J[judge.py: checks, ranges, advice]
  J --> N[note.py: facts, wording, check]
  N -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 19, TypeScript, Vite |
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Statistics | SciPy for the t and beta quantiles, the rest is plain Python |
| AI | Optional model gateway, `LLM_GATEWAY_URL` |
| Tests | pytest with sums worked out by hand, Vitest, ruff |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/real-gain-or-noise
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest -q
python -m uvicorn gaincheck.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** a pasted log is held in memory for the request and is not written to disk. The browser tab keeps its own copy until it is closed. With a gateway set, it gets the result's figures and up to two approach names, not the case texts.
- **Copied cases:** numbers, dates and month names are blanked, then three-word phrases are compared. A match of 70% or more counts as a copy. Reworded copies are missed.
- **Prices:** a wrong, critical or missing answer costs the same to put right. Critical mistakes are judged by their own limit, because one in a hundred cases would swamp the price.
- **Limits:** 12,000 runs, 1,000 cases, 8 approaches, 2.5 MB in one request. The model gets at most 60 calls an hour.
- **Data:** `tools/make_sample.py` writes the sample from a fixed seed. The seed was chosen so that each check has something to find.
- **Not included:** running the approaches, connecting to a tracing tool, sign-in.
