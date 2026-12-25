# Check what research agents claim before you believe it

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)

Agents that run their own experiments can report wins that are only luck. Here four simulated
agents try to beat a simple model, and a reviewer tests each win again on new data before it
counts.

All data is synthetic and the agents are simulated. The experiments are real calculations. There
is no hosted demo at present, so run it on your own machine.

![The two leaderboards, before and after review](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/autonomous-research-cockpit/docs/main.webp)

## Try it

Start the app as shown under Run it and open <http://127.0.0.1:8000>.

1. Read the boxes at the top: 24 attempts, 13 claimed wins, 6 replicated and 7 rejected.
2. A rejected claim is already open lower down. The agent measured a gain of +4.2pp on 3 seeds; on 24 new seeds it is +1.6pp, with an interval that reaches below zero.
3. Press **Ask the analyst (real model)**. With no model gateway set, a fixed template answers and is labelled as a template.
4. Under **Be the scientist**, press **Run my experiment** with the boxes as they are. The result is verified.
5. Tick the other four boxes, set **ridge alpha** to 0.01 and run again. Your runs show a gain of +1.7pp, but the new seeds show -1.7pp and the claim is rejected.

## What it does

| Part | What it does |
|---|---|
| Leaderboards | Up to 8 claims ranked by the agents' own gains, beside up to 8 that passed review |
| Attempts | Lists what each agent tried in each round and whether it claimed a win |
| Evidence trace | Shows one claim's verdict, the agent's seeds and scores, and the gain and interval on new seeds |
| Be the scientist | You pick the features, and the same reviewer tests your choice |

## How the AI is kept honest

- **The verdict is plain code.** A claim is verified if the low end of a 95% interval of its gain on 24 new seeds is above zero. Limit: claims are judged one at a time, with no correction for testing many.
- **The reviewer uses seeds the agents did not.** Agent seeds are drawn below 90,000, and review seeds are fixed at 100,000 to 100,023. Limit: the same seeds judge each claim, on data from the same synthetic process.
- **Numbers in the note are checked.** Digits are compared with those in the claim's facts, and a note with an unmatched run is replaced by a template. Limit: the reading is crude, so "2-4" counts as 24, and "24e3" and numbers in words pass.
- **Some notes against the verdict are replaced.** The check looks for words such as not, no, reject or fail. Limit: "The evidence contradicts the claim." passes on a verified claim.

![The evidence trace of a rejected claim](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/autonomous-research-cockpit/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> F[Simulated agents]
  F --> E[Ridge regression experiments]
  F --> R[Reviewer]
  R --> E
  A --> N[Note checks]
  N -->|analyst note| M[Model gateway, optional]
```

The model takes no part in the search or the review. It is asked for a short note when you press the button.

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Maths | NumPy |
| Page | one static HTML file with an inline script |
| Model | optional chat-completions gateway, set by `LLM_GATEWAY_URL` |
| Container | Dockerfile |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/autonomous-research-cockpit
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/uvicorn cockpit.api:app --port 8000
```

## Technical details

- **Task:** predict a noisy target from three inputs. A candidate picks groups of features and is compared with a baseline of linear terms and one interaction.
- **Scoring:** each seed draws 50 training and 40 validation points, and candidate and baseline are compared by R² on the same points.
- **Agents:** two test on one seed and two on three. Two pick at random. Two change the best claim from earlier rounds, or pick at random when there is none. Over 6 rounds they make 24 attempts.
- **Repeatable:** the fleet runs from a fixed seed, and the same choice under **Be the scientist** gives the same result.
- **Privacy:** there is no sign-in. With a gateway set, the claim's facts go to it, with an address taken from the request or connection.
- **Limits:** a gateway reply of an unexpected shape can make the note request fail.
- **API:** JSON endpoints under `/api`, and `/health`.
- **Not included:** no language-model agents and no real research data. The agents are a small random search.
