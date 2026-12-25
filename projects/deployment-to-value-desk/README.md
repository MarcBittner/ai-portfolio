# Deployment to Value Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://deployment-to-value-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

The person who delivers a large AI rollout has to say whether it will launch on the promised
week, whether people will use it, and what that is worth. This app answers from one shared
plan and shows what each pending decision would cost.

**Live demo: [deployment-to-value-desk-demo.tanglement.dev](https://deployment-to-value-desk-demo.tanglement.dev)**

All data is invented.

![The forecast cards, the blockers waiting for a decision and the delivery plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/deployment-to-value-desk/docs/main.webp)

## Try it

1. Read the four cards at the top. Launch is forecast for week 18 against a committed week 14, and three blockers wait for a decision.
2. Press **Launch with claim notes only, attachments later**, **Sync claim data nightly instead of live** and **Sponsor frees 2 hours a week for each lead**. Launch returns to week 14, but first-year consumption is $238,000.
3. Under **Launch readiness**, press **Record as met** on the three gates that offer it. Further down press **Add pilot week 4**, then go back and press **Request go decision**. The answer is "Go".
4. Now press **Add a second reviewer from the partner** and **Partner builds a read cache**. Launch moves to week 15 and consumption rises to $302,000, so here one week late is worth more than cut scope.
5. Press **Draft delivery review**. Under the text you see who wrote it, a model or the code, and a line about the check.

## What it does

One screen.

| Part | What it does |
|---|---|
| Forecast launch | A card with the launch week, beside confidence, first-year consumption and highest use |
| Blockers that need a decision | Each blocker with its decider and two options, with the trade-off written out |
| Integrated delivery plan | Milestones across customer, vendor and partner, with the path that sets the date marked |
| Launch readiness | Gates with owner and evidence, and the go decision |
| Adoption and value against the baseline | Pilot users and minutes per claim, week by week |
| Executive delivery review | A short draft for the customer's executives |

## How the AI is kept honest

- **The dates are computed, not written by a model.** Each milestone starts when the ones it waits on end, and launch is the end of the last one. A delay on a side branch moves the launch only once it outgrows the spare time there.
- **The go answer is a rule.** It needs the committed week, a decision on each blocker and every gate met. The adoption gate is read from the pilot numbers. The other open gates are met by pressing a button, with no evidence attached.
- **Keeping the date can cost scope, and the screen says so.** Two of the date-saving options lower the share of work the tool can reach, to 85% and 90%. The third takes lead hours, which the money forecast does not count.

![The launch gates with a go decision and the drafted executive review](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/deployment-to-value-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|choices and gates| A[FastAPI app]
  A --> E[Schedule, value and go rules]
  P[Fixed programme data] --> E
  A --> R[Review and its checks]
  R -->|optional| M[Model endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, uvicorn |
| Page | HTML, CSS and JavaScript served as files, no build step |
| AI | A `/v1/chat/completions` endpoint set in `LLM_GATEWAY_URL`; the code names no model |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. A model endpoint is optional. Without one the review is a plain summary written by code.

```bash
cd projects/deployment-to-value-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
export LLM_GATEWAY_URL=      # optional: address of the model service
uvicorn dtv.api:app --port 8080
```

Then open port 8080. The API is listed at `/docs`.

## Technical details

- **State:** there is no database. The page holds your decisions and sends them to be recalculated, so a reload starts over.
- **Consumption forecast:** $9,000 a week at full use, ramping over 8 weeks after launch, to week 52, scaled by the share of work your choices leave.
- **Confidence:** starts at 100. Points come off for weeks late, undecided blockers and unmet gates.
- **What leaves the app:** with an endpoint set, a fixed instruction, the plan facts, two reply settings, the app's name and a visitor id the page makes up. No key or model name is sent.
- **Failures:** a model that times out or returns an HTTP error gives the plain summary. Some malformed replies, such as an empty list of choices, make the draft fail, and the page asks you to try again.
- **Tests:** they cover the longest path, the blockers, the go rule, part of the review checks and the API.
- **Not included:** sign-in, plan editing, saved history.
