# Finding the alarm that would have caught an outage

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

After an outage, the team that runs a service asks why no alarm warned them first. This app replays
an incident against the alarms that were in place, shows which warning signs nobody watched, and
tests a new alarm before anyone adopts it.

There is no public demo: run it on your own machine. All metrics are invented by a generator, and no
real system is involved.

![The main screen](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/monitoring-miss-replay-desk/docs/main.webp)

## Try it

Start it as shown under Run it, then open http://127.0.0.1:8130.

1. The connection pool incident is loaded. Press **Replay existing alarms**. Customers were affected from minute 100, none of the three alarms fired, and a customer ticket arrived at minute 131.
2. Press **Find the blind spots**. Database connections first moved at minute 60, 40 minutes before customers were affected, and no alarm watched them.
3. Press **Ask the model to propose one**. Without a gateway, the page says it used the code's rule: connections above 161 for 3 minutes, firing at minute 63. The alarm follows as infrastructure code.
4. In the row for your own rule, enter a threshold of 100 and 1 minute, then press **Grade it**. It is rejected for a false alarm on the quiet day.
5. Press **Write it** for the postmortem paragraph, then **Run the eval** for the results by incident class.

Pick the replica lag incident at the top to see another kind of miss: an alarm exists, but its threshold is above anything the replica reached.

## What it does

| Part | What it does |
|---|---|
| Incident | Four generated incidents: connection pool exhaustion, replica lag, a pod restart loop and Lambda throttling |
| Replay | Runs the three alarms in place over the incident, with a small chart for each of eight signals |
| Blind spots | Lists the signals that moved, earliest first, with the alarm status of each |
| Propose an alarm | Takes a model's proposal or the code's own, or grades one you type |
| Postmortem | Writes one paragraph from the replay results |
| Eval | Scores the method on 10 generated incidents of each class, plus 10 quiet days |

## How the AI is kept honest

- **A replay decides, not the model.** A proposed alarm is accepted only if it fires before customers are affected and stays silent on a quiet day. Limit: one generated incident and one quiet day, and an early firing on noise still counts.
- **The model does not work out the threshold.** It names a metric and a factor, and code multiplies the factor by that metric's quiet-day maximum, then rounds. Limit: the model still chooses the factor.
- **A miss has a type.** A signal that moved and has no alarm is blind. One that moved and whose alarms did not fire is loose. Limit: an alarm that fired late still counts as covered, and a signal that did not move gets no type.
- **Code writes the postmortem's facts.** The model may add closing words, kept only if they hold no digits 0 to 9 and number at most 40. Limit: numbers spelled as words pass, and the advice itself is not checked.

![The page after steps of Try it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/monitoring-miss-replay-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> S[Generated incident and quiet day]
  S --> R[Alarm replay and grading]
  A --> M[Model gateway, optional]
  M --> R
  R --> T[Alarm definition]
  R --> P[Postmortem]
  M --> P
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML page with its own script |
| Model | A chat-completions gateway, set with `LLM_GATEWAY_URL` |
| Output | A CloudWatch alarm written as infrastructure code |
| Tests | pytest, Ruff |

## Run it

Needs Python 3.11 or later with venv.

```bash
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve        # http://127.0.0.1:8130
```

## Technical details

- **Data:** a seeded generator makes 180 one-minute values for eight signals. Customer impact is p99 latency above 1500 ms for 3 minutes.
- **Signal onset:** from minute 45 on, a signal counts as moved when it stays well above its earlier level for 3 minutes in a row.
- **Code's rule:** its threshold is the larger of 1.15 times the quiet-day maximum and a margin over the first 45 minutes of the incident, then rounded.
- **Model reply:** code looks for `metric=`, `factor=` and `for=` in it. If its rule fails the replay, the code's rule is used.
- **Eval:** the cause is planted in the generated data, so a pass checks the method, not a model.
- **Not included:** your own metrics, a connection to a monitoring system, saved results or sign-in. The alarm definition is text and is not applied.
