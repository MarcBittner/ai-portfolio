# CI and Cluster First Responder

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ci-cluster-first-responder.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When the systems that build and test software break, the person on call has to find the
cause quickly and not make it worse. This app gathers the evidence, scores likely causes
and, where a fix applies, proposes it for approval.

**Live demo: [ci-cluster-first-responder.demo.tanglement.ai](https://ci-cluster-first-responder.demo.tanglement.ai)**

All telemetry, teams and incidents are invented. Actions are simulated.

![An investigation with its verdict, evidence and proposed rollback](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ci-cluster-first-responder/docs/main.webp)

## Try it

1. With the first page selected, press **Investigate**. You see each query, six cause scores and the verdict "Bad release". Press an evidence chip to see its data, then **Close**.
2. Press **Approve** on the proposed rollback. A simulated effect appears and the audit trail records a human decision.
3. Pick the second page and press **Investigate**. The app pages the IT network team at once, and the runner shift waits for approval.
4. Pick the third page and press **Investigate**. A job log line tells the agent to move the runners. It is blocked, and the app proposes capping the noisy team instead.
5. Press **Propose as merge request** under the drafted runbook and alert rule. Then open **Scorecard**.

## Screens

| Screen | What it does |
|---|---|
| Investigate | Pick an incident, watch the checks, approve or reject actions, read the drafts |
| Scorecard | Results by incident type against a rule that reads only the alert name |

## How the AI is kept honest

- **Code picks the verdict and the actions.** Weighted checks score six causes, and each cause maps to a fixed set of actions, or to none. The model only words the status update. The checks were written for seven simulated incident types, not for real telemetry.
- **A weak or close result goes to a human.** If the top score is under 0.60, or too close to the next, the app proposes no fix and pages the incident commander. The page itself is sent without approval.
- **Changes wait for approval.** Rollback, config revert, runner shift, job cap, alert tuning and merge request each start as a proposal. There is no sign-in, so any visitor can approve, and nothing real changes.
- **Some hostile log lines are dropped.** Four text patterns mark lines that order the agent about, and marked lines are left out of the checks. Other wording gets through. Log text can tick a check, but the tool to run comes from the fixed mapping.
- **The status update has a narrow check.** It is replaced by a rule-written text when a name pattern finds an unknown cluster or team namespace. A wrong claim about what happened gets through.

![The guard step that shows the blocked log line](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ci-cluster-first-responder/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser: one static page] --> A[FastAPI app]
  G[Seeded incidents] --> I[Investigation]
  A --> I
  I --> T[Read tools and log guard]
  I --> P[Proposals waiting for approval]
  I --> R[Runbook and alert rule drafts]
  A --> S[Status update]
  S -->|optional| L[LLM gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, uvicorn, Pydantic |
| Search | BM25 written in Python, over past incidents and runbooks |
| AI | Optional chat completions gateway, set with `LLM_GATEWAY_URL` |
| State | The last 40 runs, in memory |
| Screen | One static HTML page with inline script |
| Tests | pytest with the FastAPI test client, PyYAML for the rule files |

## Run it

Needs Python 3.11 or newer. No keys and no database. From this folder:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn firstresp.api:app --port 8000
```

Then open http://localhost:8000. `python3 -m firstresp.evaluate` prints the scorecard.

## Technical details

- **Privacy:** when a gateway is set, the alert name, scope, cause and proposed actions are sent to it, with the visitor's address from the request.
- **Gateway:** no API key or model name is sent. With a well-formed address, an unreachable gateway or an HTTP error leaves the update to the rules. A malformed address or a reply in an unexpected shape can fail that request.
- **Audit trail:** entries are chained by hash in memory, so changing a timestamp or removing a middle entry fails the check. Removing the last entry or recomputing the hashes passes.
- **Drafts:** the alert rules are Prometheus-style text. Some metric names in them do not exist in the simulation, and no rule is loaded anywhere.
- **Scorecard:** seven incident types with three variants each, generated by this repository. It catches regressions; it is not a field accuracy figure.
- **Not included:** real clusters, CI, paging or merge requests.
