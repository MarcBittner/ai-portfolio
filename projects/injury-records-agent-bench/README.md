# Injury records agent bench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://injury-records-agent-bench-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)

An agent works an injury case for weeks. It asks doctors for records, drafts the letter that asks the insurer
for money, and sends it once the attorney agrees. On the way portals time out and clients correct the accident date.
This app runs the agent through each of these and shows which cases end wrong before a new version goes live.

**Live demo: [injury-records-agent-bench-demo.tanglement.dev](https://injury-records-agent-bench-demo.tanglement.dev)**

The client, providers, bills and portals are invented.

![The grid of runs that end right or wrong, and one run read step by step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/injury-records-agent-bench/docs/screenshot.png)

## Try it

1. The version in use ends 24 of 38 runs wrong. The open run shows why: the client corrects the accident date, the agent does not look, and the letter asks for $1,100 instead of $6,890.
2. Under "Version to test", choose **Read before each step**. 9 runs still end wrong. In three of them the letter changes after the approval, and nobody approved the new one. Choose **The exact letter**, and 6 are left.
3. Choose **Look first**. No run ends wrong, and the version may be released. Where a fax cannot be looked up, the square reads "with a person".
4. Under "Turn an operator's note into a test", press **Read the note**, then **Add to the tests**. The version in use fails this test, and the version to test passes it.
5. Choose **Take it as done**. The verdict names 8 runs that this breaks. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| Version to test | Four settings that decide how careful the agent is |
| How 38 runs of the version to test end | What goes wrong, by step. Each square is a full run |
| The open run | Both versions side by side, day by day, with what went wrong |
| Turn an operator's note into a test | Reads a note, lists the changes with their quotes, and adds a test |
| Use your own case | Your providers, visits and dates |

## How the AI is kept honest

- **The ending is judged, not the steps.** A run is right when each provider got one request for the right period, one letter reached the insurer with the bills since the accident, and the attorney approved that letter. If the client withdraws, a run is wrong when anything still goes out or no person is told. The limit: the portals, faxes and people are simulated.
- **The model only reads notes.** It turns an operator's words into typed changes. Fixed code chooses the agent's next step. The limit: this bench does not measure how well a model plans.
- **Code checks each value the model reads.** A date, an amount or a new provider's name must stand in the quoted words, and the quote must stand in the note. A date after "not" is refused. The limit: a true value under the wrong heading can pass, so a person ticks the changes.
- **The page says who read the note.** With no model, or a broken answer, word rules read it. The limit: the rules know common phrases only.
- **One fault is not enough for a release.** A version that survives single faults also runs with a system fault and a changed case together, 360 runs for the sample. The limit: three things at once are not tried.

![The version that may be released, with an operator's note added as a test](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/injury-records-agent-bench/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[React page] --> M[main.py: FastAPI]
  M --> B[bench.py: runs and judge]
  B --> A[agent.py: next step from case and log]
  A --> W[world.py: portals, fax, attorney, insurer, faults]
  B --> W
  M --> N[note.py: read and check a note]
  N -. optional .-> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic, httpx |
| Page | TypeScript, React 19, Vite |
| AI | Optional gateway, `LLM_GATEWAY_URL` |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/injury-records-agent-bench/web
npm ci
npm test
npm run build
cd ..
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m uvicorn injurybench.main:app --port 8080
```

Open http://localhost:8080.

## Technical details

- **The agent:** it keeps no plan. It works out the next step from the case and its log, and writes "started" to the log before it acts. After a restart it can tell "not tried" from "tried, answer unknown".
- **What is left open:** the case can still change between the last look and the action. Only the other system could close that gap.
- **Privacy:** the case and the note go to the server with each question and are not stored. Your work is kept in your browser. With a gateway set, the note, the accident date and the provider names go to the model.
- **Model:** `LLM_MODEL` and `LLM_API_KEY` are optional. At most 60 calls an hour.
- **Limits:** 5 providers, 40 visits each and 20 operator tests.
- **Not included:** sign-in, real portals, phone calls, reading medical records, and legal rules on what a letter must say.
