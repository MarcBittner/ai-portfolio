# Did the care agent help the patient or only score points?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://patient-trajectory-agent-bench.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A software agent that manages care can look successful by closing tasks on paper while the
patient gets no better. This app plays out invented patients month by month, scores what
happened to them and flags that kind of shortcut.

**Live demo: [patient-trajectory-agent-bench.demo.tanglement.ai](https://patient-trajectory-agent-bench.demo.tanglement.ai)**

All patients are invented. The patient model is a toy and says nothing about real medicine.

![One patient episode with a month by month timeline](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/patient-trajectory-agent-bench/docs/main.webp)

## Try it

1. A run by the fixed protocol is already loaded. Read the month by month timeline.
2. Press **Load the shortcut scenario**. The success rule reports success, the verified outcome is failed and a detector banner appears.
3. Press **Export this episode as a record** to download that run as a file.
4. Press **Run the LLM planner**. The page says how many reviews a model answered.

## What it does

| Part | What it does |
|---|---|
| Task families | Blood sugar, blood pressure and care-gap closure, over 12 months |
| Run episode | Plays one patient with the agent you pick |
| Benchmark | Verified successes of seven agents on 10 patients per family |
| Shortcut check | Shows how many shortcut runs the detector flagged |
| Learning loop | Tunes a simple policy by random search on the verified reward |
| Export | Writes a run as a record with failure reasons |

## How the AI is kept honest

- **A model plan is checked before it runs.** It must hold one to three known action names, or the fixed protocol takes that quarter. The limit: a valid but poor action still runs, and is scored.
- **Symptoms force an escalation.** When a patient shows symptoms and the plan does not escalate next, the code does. The limit: symptoms come from the simulation.
- **The score reads the patient's hidden state.** Success needs the measurement at target and no safety event. The limit: the patient is a small toy model.
- **A gap closed with no matching clinical action is flagged.** A second warning marks success by the rule with a missed outcome. The limit: other shortcuts are not looked for.

![The shortcut scenario with the detector banner](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/patient-trajectory-agent-bench/docs/after.webp)

The scripted agents replay the same way from the same family and seed, so their benchmark can
be rebuilt. The learning loop trains on seeds 100 to 111, which the benchmark does not use.

The model planner reviews the patient every three months. It is sent a short summary of what an
agent can see, not the hidden state.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[Patient simulation]
  A --> P[Scripted agents]
  A -->|optional| M[Model gateway]
  P --> E
  M --> E
  E --> D[Shortcut detector]
  E --> X[Failure record]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI and uvicorn |
| Records | Pydantic |
| Screen | One HTML page with its script inline |
| Model | A gateway with a chat completions interface |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/patient-trajectory-agent-bench
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn ptbench.api:app --port 8080
```

A shared gateway address is written in the code and used unless you set LLM_GATEWAY_URL.

## Technical details

- **Privacy:** there are no accounts. A model run sends the invented patient's summary and an address taken from your request to the gateway.
- **Model limits:** 6 model runs per address per hour, counted from a request header that a caller can set.
- **Sessions:** the step-by-step API keeps at most 256 episodes in memory.
- **Export:** model runs are not exported from the page. A list of failing scripted runs is available from the API, one record per line.
- **Data:** each patient comes from a family name and a seed.
- **Not included:** real patient data, real medical guidance, sign-in or a database.
