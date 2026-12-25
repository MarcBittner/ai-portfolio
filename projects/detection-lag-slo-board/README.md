# Detection lag SLO board

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://detection-lag-slo-board.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A security monitoring service can be up and still be blind: events arrive, wait in a
queue, and no rule looks at them for twenty minutes. This board shows which customers
are behind, raises an incident, and replays a fix before someone approves it.

**Live demo: [detection-lag-slo-board.demo.tanglement.ai](https://detection-lag-slo-board.demo.tanglement.ai)**

Customers, events and incidents are invented. Production actions are simulated.

![The board after one customer floods the shared queue](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/detection-lag-slo-board/docs/main.webp)

## Try it

1. The page opens on **One customer floods the shared queue**. All 6 customers are behind, up to 25.6 minutes.
2. Press **Run triage**. The rules give a cause and the evidence they rest on is highlighted.
3. Press **Double the parser replicas**, then **Purge the backlog**. Both are blocked, the first because customers stay behind, the second because unchecked events would be thrown away.
4. Press **Move the noisy customer to its own consumer group**, type in **Your name** and press **Approve and apply**. You get a post-incident review and an alert rule.
5. Press **A log source goes quiet**. Lag reads 0, and the incident still opens.

## What it does

| Part | What it does |
|---|---|
| Detection lag by customer, minutes | A chart and a table: lag, silent minutes, unchecked events, burn rates, paging state |
| Triage | A rules verdict, the model's reading, six evidence lines |
| Pick a fix | Six fixes, each replayed before it can be approved |
| Post-incident review | Timeline, cause, fix, approver and follow-ups |
| Alert rule (Terraform) | Generated Grafana rule text |

Four faults are built in: a traffic flood, a slow parser release, a slow model call in
the detection stage and a silent log source.

## How the AI is kept honest

- **The rules hold the verdict.** Code computes burn rates, the cause and the fix check without a model. Limit: the rules were written alongside the four faults, so their agreement proves nothing about real incidents.
- **A model reading must cite an evidence number.** A disagreement with the rules is shown. Limit: the number need not support the cause.
- **A fix must pass a replay.** The server refuses approval if the fix drops events or leaves a customer outside the objective at the last replayed minute. Limit: only that minute and dropped events decide.
- **Silence counts against the objective.** A source quiet for more than 10 minutes makes the minute bad, though lag looks perfect. Limit: a source sending only part of its events is not modelled.
- **Approval asks for a name.** The server wants 2 to 40 characters. Limit: the name is not verified, and two spaces sent straight to the API are accepted.

![A blocked fix, with the replay's reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/detection-lag-slo-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[sim.py: queue model]
  A --> O[slo.py: burn rates]
  O --> S
  A --> L
  A --> T[triage.py: rules, fix check, review]
  T --> S
  T --> O
  T --> L[llm.py]
  L -.optional.-> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn, one static HTML page |
| Simulation | A minute-by-minute queue model in Python |
| AI | Optional chat-completions gateway, called with the standard library |
| Tests | pytest on paging, the fix check, the rules, reply checks and the API |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/detection-lag-slo-board
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn detlag.api:app --port 8080   # open http://127.0.0.1:8080
```

Without `LLM_GATEWAY_URL` the page shows the rules verdict and says why there is no
model reading. A gateway must accept chat-completions requests; the request sends no key
and no model name.

## Technical details

- **Objective:** in 99.5% of minutes, a customer's detections are at most 5 minutes behind and no source has been quiet for more than 10.
- **Paging:** the error budget burn must be above 14.4 times over both the last hour and the last 5 minutes.
- **Simulation:** the fault starts at minute 30, fixes are applied at minute 60 and replayed to minute 90.
- **Privacy:** the model gateway gets instructions, the evidence lines, the list of causes and an address for the caller, which a forwarding header can change. The app's code writes the approver's name to no file.
- **Model failures:** a refused connection or an HTTP error gives no second reading. A malformed gateway address or reply can fail the triage request.
- **Not included:** a running Kafka or Kubernetes cluster, and applying the Terraform. The numbers show how the controls behave, not how a real system performs.
