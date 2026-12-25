# Game fleet desk: traffic spike, live update and incidents

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://game-fleet-spike-rollout-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team running an online game has to add servers when players pour in and update those servers
while games are still being played. This app simulates both at once and shows how many games a
given set of settings would kill.

**Live demo: [game-fleet-spike-rollout-desk.demo.tanglement.ai](https://game-fleet-spike-rollout-desk.demo.tanglement.ai)**

The fleet, the traffic and the incidents are invented.

![Three sets of settings compared for the viral video spike](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/game-fleet-spike-rollout-desk/docs/main.webp)

## Try it

1. Leave **Viral video** picked and press **Run naive rollout**. The card says FAIL, with 2725 games killed and 1123 turned away.
2. Press **Run default policy**. It passes with no games killed, at a cost of 35829 server-minutes.
3. Press **Ask for a better policy (model)**. Three cards appear. With a usable model answer the third holds settings taken from the model's answer. With no model set up it holds those of a search in code. The line above says which.
4. Open **2 Incident triage**, press **Lobby errors right after a rollout**, then **Triage with the model**. The rows the answer cites light up, and two labels say how the citations held up.

## Screens

| Screen | What it does |
|---|---|
| Spike and rollout | Runs a traffic pattern with a rolling update, grades the settings and writes a runbook |
| Incident triage | Shows the log, metric, database and edge rows of three incidents and checks an answer's citations |

## How the AI is kept honest

A model is optional. It proposes settings and incident answers.

- **The simulator gives the verdict.** A run passes when, after the warm-up, no game is killed or turned away, at most about 1% wait a minute or more and the update finishes. The limit: it is a simple model of one fleet, with 50 games per server and a 3 minute start.
- **Settings out of range are not run.** The first JSON object in the answer, as parsed, is rejected for an unknown name, a text where a number belongs or a value outside its range. The limit: a setting the model leaves out takes the default, so `{}` is graded as the default under the model's name.
- **Cited row ids are checked.** An id such as `[z9]` that is not among the rows rejects the answer. The limit: only one small letter and digits in their own brackets are read, and the words of the answer are not checked.
- **A search in code gives a yardstick.** It tries 144 settings and keeps the cheapest that passes. The limit: a cheaper setting outside that grid is not found.

![A model answer on an incident with its cited rows lit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/game-fleet-spike-rollout-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Fleet simulator]
  A --> T[Settings search] --> S
  A -.optional.-> M[Model gateway]
  M --> V[Range check] --> S
  M --> C[Citation check]
  A --> I[Seeded incidents] --> C
  S --> R[Runbook text]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file with plain inline scripting |
| Model | Optional, through a chat completions gateway |
| State | No database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/game-fleet-spike-rollout-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src uvicorn gamefleet.api:app --port 8062
```

Then open http://localhost:8062. Set `LLM_GATEWAY_URL` to turn on the model.

## Technical details

- **Simulation:** one step per minute, 55 minutes of warm-up and then 180 measured. Games last 10, 25 or 50 minutes. The update starts at minute 20.
- **Servers:** a server being retired takes no new games and leaves when empty, or when its drain deadline passes, which kills the games still on it. The `terminate` scale-in setting kills games at once.
- **Traffic:** three patterns, **Steady evening**, **Viral video** and **Evening ramp**.
- **Runbook:** the settings and expected numbers come from the run. The preconditions, abort rules and rollback text are fixed, and the database limit they mention is not simulated.
- **Code answer:** with no model set up, triage shows text written from the incident's own label, with rows picked by fixed phrases.
- **Privacy:** the fleet holds no player records. With a model on, the gateway gets the forwarding header's first entry, or else your address, as an identifier. A settings request also sends the first 200 characters of your goal, the traffic description and a summary of the default run. Triage sends the incident title and rows.
- **Limits:** this is a simulation, not a cluster. There is no network or database model, and the app applies no change to real servers. A goal over 240 characters or some malformed gateway replies end in an error.
