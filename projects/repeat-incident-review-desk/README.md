# Repeat incident review desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://repeat-incident-review-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When an outage happens twice, a team needs to know why: was a fix never checked, or was it too
narrow? This app replays an incident history and answers that for each incident.

**Live demo: [repeat-incident-review-desk.demo.tanglement.ai](https://repeat-incident-review-desk.demo.tanglement.ai)**

The company, incidents, action items and engineers are all invented.

![Incident list with a verdict for each and the action items not yet verified](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/repeat-incident-review-desk/docs/main.webp)

## Try it

1. On **Incidents**, read the verdicts: N1 and N3 are process failures, N2 is a recurrence despite a verified fix, and N4 is new. The table below lists action items never verified, longest past their due date first.
2. Press **Review** on N1, then **Draft decision line**. A model is asked for two sentences. The page names which model tier answered and shows the draft as accepted or rejected.
3. Choose N2. Two certificate fixes were verified and a certificate still expired, so the finding is the fix's scope. Its SOC 2 table shows no customer notice.
4. Open **Action lint**, press **Vague**, then **Complete**. One fails, one passes.
5. Open **Check the checks** for the replay and draft guard cases.

## Screens

| Screen | What it does |
|---|---|
| Incidents | Lists the incidents with a verdict each, and the action items not yet verified |
| Review | Earlier incidents and fixes per cause, the draft decision line, agent review and SOC 2 evidence |
| Action lint | Tests an action item for a team, a due date, a mechanism, a way to verify it and vague phrases |
| On-call load | Pages per engineer in 30 days, with a flag for heavy load |
| Check the checks | Replay results, lint samples and draft guard cases |

## How the AI is kept honest

- **Code decides the verdict.** Plain functions compare each cause with earlier incidents. The model only words the decision line. It is only as good as the causes recorded on each incident.
- **Closed is not fixed.** An action item counts as fixed once it has a verification date. An item closed without one still makes the next incident with the same cause a process failure. The app trusts that date as recorded.
- **The draft is checked against the evidence.** The check matches text: ids, the team name and a few words. It does not judge the reasoning.
- **Some blame and invented figures are caught.** A short list of phrases such as "human error" is rejected, and so is a run of digits that appears nowhere in the facts. Other wordings of blame pass, and so can a figure made of pieces found in the facts.
- **The plain text stays.** When the gateway has no model to offer, the page says so.

![The review of one incident with its draft decision line and earlier fixes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/repeat-incident-review-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> E[engine.py: verdicts, SOC 2, lint]
  A --> D[draft.py: facts, prompt, checks]
  E --> L[library.py: invented history]
  D --> E
  A -->|optional| M[chat-completions model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own script |
| Data | Written into `library.py` |
| Model | Optional, through a chat-completions gateway |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11 or newer. Run from this folder. The app is then on port 8000.

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/pytest -q
.venv/bin/ruff check src tests
.venv/bin/uvicorn rird.api:app --port 8000
```

For model drafts, set `LLM_GATEWAY_URL` before the last command. Without it the button still answers, saying the model was not used.

## Technical details

- **Verdict rule:** for each cause of an incident, take earlier incidents with the same cause and the action items filed under that cause, with their status on the incident's date. An unverified item, or an earlier incident with no item, gives a process failure. If all are verified it is a recurrence. With no earlier incident it is new. The incident takes its worst cause.
- **SOC 2 evidence:** severity and detection (CC7.3), response time, customer notice for severity 1 and 2 (CC7.4), and a postmortem held within 5 business days or not yet due, plus an owner and date on recorded action items (CC7.5). The review date is fixed in the code.
- **On-call flag:** 25 or more pages, or 10 or more after-hours pages, in 30 days.
- **Agent changes:** an agent-written change needs a reviewer other than the person who ran the agent.
- **Lint limits:** the lint matches words. A sentence can pass while saying the opposite of what it should.
- **Privacy:** no database and no sign-in. A draft request sends invented facts and an address from the forwarding header or the connection, for rate limiting.
- **Tests:** the replay labels were written by the author, so it guards against regressions only.

