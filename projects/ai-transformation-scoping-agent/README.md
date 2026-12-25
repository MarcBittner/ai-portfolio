# AI transformation scoping agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-transformation-scoping-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A business wants to use AI but does not know where to start. This app reads short
descriptions of how its work gets done, picks the task to automate first, builds a trial
message sorter for it, and tests it before writing a playbook.

**Live demo: [ai-transformation-scoping-agent.demo.tanglement.ai](https://ai-transformation-scoping-agent.demo.tanglement.ai)**

The three customers, their notes and their messages are invented.

![Candidates ranked by expected hours, with the facts each was read from](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-transformation-scoping-agent/docs/main.webp)

## Try it

1. Press **1. Ridgeway: where should AI start?**. The pick is the supplier invoice inbox at 82 expected hours a week, not rate quotes, which take the most hours. The prototype shows READY.
2. Press **2. Pinecrest: the prototype is blocked, why?**. It shows BLOCKED: a new supplier portal sends a format the sorter has not seen.
3. Under "Route a message yourself", press **new portal format**, then **Route it**. The message goes to a person.
4. Press **3. Apply the fix and re-check**, then **Route it** again. After retraining, this example is routed automatically.
5. Press **4. Show the eval** to see how the reading, the ranking, the gate and the diagnosis score.

## What it does

| Part | What it does |
|---|---|
| Where AI changes the outcome | Ranks four tasks by expected hours, with risks and first-week tasks |
| Prototype the top candidate | Trains a sorter, tests it on a second set of generated messages, shows READY or BLOCKED |
| Route a message yourself | Shows which queue a short message would go to, or that a person gets it |
| Eval | Re-runs the offline tests of the reading, ranking, gate and diagnosis |

## How the AI is kept honest

- **Code picks where to start.** Patterns read each description, and a formula scores it: manual hours, less exceptions, times how automatable the work is. Hover a flag to see the sentence behind it, if one was found. The limit: the patterns were written alongside these descriptions.
- **No playbook or savings figure until the gate passes.** The gate tests precision, the share routed without a person, the weakest channel, and mistakes on messages only a person should handle. The limit: it lets up to 10% of those through, and the test messages are generated, not real.
- **Mostly unfamiliar messages go to a person.** The sorter reads runs of the letters a to z. If fewer than half of those words and word pairs were seen in training, it does not route. The limit: familiar words with a new meaning, or text in another script, can get through.
- **A model's summary is checked before it is shown.** It must contain "start with", the picked name and the hours, and a new number such as 99 gets it dropped. The limit: the check does not read meaning, so "do not start with" would pass.
- **The model's labels are hints.** For messages the sorter declines, a model may suggest a label. It is listed beside the true one and changes no route.

![A blocked prototype with its failed checks and diagnosis](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-transformation-scoping-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[Read and rank]
  A --> P[Message sorter and gate]
  D[Generated messages] --> P
  A -->|if ticked| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, uvicorn |
| Sorter | A word-counting text classifier written in this project |
| Data | Write-ups and message templates in the source, kept in memory |
| Page | One static HTML file with inline script |
| AI | An optional model gateway, called over HTTP |
| Tests | pytest and an offline eval |
| Packaging | Dockerfile |

## Run it

Needs Python 3.11 or newer and a shell that runs `run.sh`.

```bash
cd projects/ai-transformation-scoping-agent
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

The app is then on port 8051 unless `PORT` is set. Set `LLM_GATEWAY_URL` to enable the checkbox for the model. Without it the box is greyed out.

## Technical details

- **Scoring:** feasibility weights are 0.30 for labelled history, 0.25 written rules, 0.20 an API, 0.15 no judgement needed and 0.10 not regulated.
- **Gate, on figures rounded to three places:** precision at least 0.95, routed without a person at least 0.65, weakest channel at least 0.40, human-only messages auto-routed at most 0.10.
- **Data:** each customer has 360 training, 240 held-out and 40 fix messages, generated from seeds.
- **Hours:** the savings figure is a formula on the measured precision, with time for spot checks and wrong routes. Nothing is measured on real work.
- **Privacy:** there is no sign-in and no database. With the box ticked, the model gateway is called with a visitor id taken from the request.
- **Limits:** short messages only. The sorter calls no customer system.
