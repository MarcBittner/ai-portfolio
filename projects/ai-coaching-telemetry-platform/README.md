# AI coaching with private transcripts and team measures

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-coaching-telemetry-platform.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

People get private coaching on how they use AI. Their leaders want to know whether teams are
getting better at it. This app gives leaders team measures without showing them transcripts.

**Live demo: [ai-coaching-telemetry-platform.demo.tanglement.ai](https://ai-coaching-telemetry-platform.demo.tanglement.ai)**

The company, people and sessions are invented.

![A coaching session with suggested skill signals](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-coaching-telemetry-platform/docs/main.webp)

## Try it

1. Signed in as Maya Chen, open **Week 7: board summary** and press **Extract skills (offline rules)**. Suggestions appear, each with a quote from the session.
2. Press **Accept** on two, change the level of a third, then press **Undo last step** on it.
3. Open **Week 7: injected instruction** and press **Extract skills (language model)**. The page says which tier answered.
4. Open **Leader view** for team changes with intervals, a skill grid and the hidden small team.
5. Open **Try to break it** and press the buttons, then look at **Audit** and **Evals**.

## Screens

| Screen | What it does |
|---|---|
| My coaching | Your sessions, the suggested skills, and whether you share levels with the roll-up |
| Leader view | Team and company changes, with small teams hidden |
| Try to break it | Real requests under other identities, with the server's answer |
| Audit | Your own actions; leaders see counts |
| Evals | Rule scores per skill, seeded against measured gains, and privacy checks |

## How the AI is kept honest

- **The model suggests, code checks.** A suggestion needs a known skill and a quote found, ignoring case and spacing, in the session's scrubbed messages. A quote that matches a list of scorer-directed phrases, or that the rules read as other skills only, is dropped. Other phrasings of an instruction can get through.
- **A new suggestion counts after you accept it.** The sample history was accepted when the data was built. A suggestion the rules cannot back is held at level 1, though you can raise it.
- **Small teams are hidden.** A team with fewer than 3 people sharing is left out of the tables and the company total. Comparing totals before and after someone opts out could still reveal something.
- **The roll-up reads pseudonymous events.** Its code is handed the database of skill events, not the one with transcripts and names. There is no real login: anyone who sends another user's identity header can read that user's sessions.
- **The model gets a scrubbed copy.** Emails, long numbers that look like phone numbers and the sample people's names, as written with capitals, are replaced. Other names are not.

![The leader view with intervals and a hidden team](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-coaching-telemetry-platform/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[(Private: transcripts and names)]
  A -->|scrubbed text| M[Model gateway]
  M --> V[Checks]
  V --> P
  P -->|accepted levels| T[(Events under pseudonyms)]
  T --> R[Roll-up for leaders]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Data | Two SQLite databases in memory |
| AI | Optional chat completions gateway; keyword rules stand in |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or later. Set `LLM_GATEWAY_URL` to use a model.

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/pytest -q
.venv/bin/uvicorn coachtel.api:app --port 8080
```

## Technical details

- **Measure:** compares each person's skill levels from week 5 on with weeks 1 and 2, with a 95% interval from 2000 resamples over people. A team reads as sharper only if the whole interval is above zero.
- **Skills:** context, specificity, verification, iteration and judgment. A model level is capped one above what the rules found.
- **Evals:** hand-written cases with a gate against recorded scores. Generated sessions score separately because they share the rules' vocabulary.
- **Limits:** a keyword rubric is a stand-in for a validated measure. A model reply that is valid JSON but has an unexpected shape may not be handled.
- **State:** rebuilt at start, and `POST /api/reset` restores it for everyone.
