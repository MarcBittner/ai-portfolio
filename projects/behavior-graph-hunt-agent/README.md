# Behavior graph hunt agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://behavior-graph-hunt-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Some intruders use a real account and no malware, so there is no signature to match. This app
helps a security analyst hunt for them by asking what is unusual for this person and their team,
and lists events behind each reason.

**Live demo: [behavior-graph-hunt-agent.demo.tanglement.ai](https://behavior-graph-hunt-agent.demo.tanglement.ai)**

All people, systems and events are invented.

![A hunt lead with its behavior graph and evidence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/behavior-graph-hunt-agent/docs/main.webp)

## Try it

1. Leave the first hypothesis selected and press **Run hunt**. A small table shows four steps and who each one picked up. Below it are the findings, with "priya" tagged as a hunt lead.
2. Press the card for "priya". The graph draws three red dashed lines to things that are new to this person and the whole finance team. The evidence table lists the events.
3. Press the card for "dana". Dana also touched something new, but other engineers did too, so the score is 0 and the tag says "explained".
4. Go back to "priya" and press **Explain it**. The answer can take a while.
5. Press **Write the detection and backtest it**, then **Mark as expected (re-baseline)**. You see a rule, a comparison with an "anything new" rule, and then the lead disappears.

## What it does

| Part | What it does |
|---|---|
| Start from a hypothesis, not an alert | Three ready hypotheses, or your own words matched by keyword |
| What the parallel steps found | A card for each person with a signal, with a score and a verdict |
| Their behavior graph | What the person touched, logins aside: usual, new but done by the team, or new to both |
| Evidence | The reasons behind the score and up to six events for each |
| Mark as expected (re-baseline) | Adds that person's events to the hunt's baseline for this page. The backtest ignores it |

## How the AI is kept honest

The model only words a finding. It does not score it.

- **The event ids a model cites are checked.** It reads E and the next four digits, needs at least one, and each must belong to the finding. A text reply that fails is swapped for code-written text. A longer number is cut to four digits, and the words around an id are not checked.
- **Code decides the verdict.** Each hunt runs four of the five checks, their points add up, and 5 makes a hunt lead. The points are set by hand for this invented data.
- **A teammate doing the same thing explains new access.** It adds no new access points. The other side of this: an intruder who does only what a teammate already does, on the same systems, raises no new access signal.
- **The detection is replayed before anyone trusts it.** Each day from day 8 is judged against earlier days, plus what teammates start that same day. It replays fixed new access, hour and volume checks, not the rule text. There is only one planted intrusion.
- **It works without a model.** With none configured, code joins the finding's own sentences into the explanation and says so. It reads stiffly.

![The detection rule and its backtest against an anything new rule](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/behavior-graph-hunt-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  W[Seeded event log] --> G[Behavior graph baseline]
  A --> H[Hunt steps in a thread pool]
  G --> H
  A --> N[Explanation and citation check]
  N -.->|optional| M[Chat completions endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Server | FastAPI, Uvicorn and Pydantic |
| Page | One static HTML file with inline script |
| Data | Events built in memory from a fixed seed, no database |
| AI | Optional chat completions endpoint |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/behavior-graph-hunt-agent
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn behaviorhunt.api:app --app-dir src --port 8080
```

Then open http://localhost:8080 in a browser. To have a model write explanations, set `LLM_GATEWAY_URL` to the base address, without /v1, of an OpenAI-style chat completions service that needs no key and no model name.

## Technical details

- **Data:** 30 days of activity for 12 people in four teams. The first 27 days are the baseline for the hunt. One intrusion is planted, next to harmless look-alikes: a team adopting a new service, a person travelling, another trying one new thing, a weekly night backup.
- **Privacy:** a configured model receives the invented person name, team, verdict, signals and a few event lines. The page also sends a random visitor id.
- **State:** what you mark as expected lives in the page. A reload forgets it.
- **Tests:** they cover the verdicts, the peer rule, the backtest, the citation check and the API path.
- **Limits:** synthetic data and one planted intrusion, so the backtest shows the method and is not a detection rate. There is no sign-in.
