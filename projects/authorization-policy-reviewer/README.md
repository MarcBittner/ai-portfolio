# Find access rules that let the wrong person in

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://authorization-policy-reviewer.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Rules about who may see or change what are easy to get slightly wrong. This app reviews a
sample set of such rules, shows a query behind each problem it finds, and tries a fix on a
copy.

**Live demo: [authorization-policy-reviewer.demo.tanglement.ai](https://authorization-policy-reviewer.demo.tanglement.ai)**

The tenant, its people and its rules are invented. No real permission system is reached.

![The review trace beside the list of findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/authorization-policy-reviewer/docs/main.webp)

## Try it

1. Press **Review the schema**. The trace shows the agent's steps as they happen. When it ends, 12 issues are reported and 3 look-alikes are rejected.
2. Press the first finding, about a wildcard on document editors. You see the rule, the queries with their proof path, the severity, the proposed change and the re-check.
3. In that finding, press **Explain with the model**.
4. Press **Try out-of-scope requests**. A check in another namespace and a write are blocked, and a check in scope is allowed.
5. Tick **skip the verifier (shows what it prevents)** and review again. The look-alikes now appear as findings.

## What it does

| Part | What it does |
|---|---|
| Agent trace | Shows the agent's steps as they happen, with a kill switch |
| Findings | Each reported or rejected candidate, with its evidence |
| Scope guard | Shows the allowed namespace, operations and call budget |
| Run summary | A short summary after a review ends, from a model or a template |
| Eval against the seeded ground truth | Precision and recall with and without the verifier |
| The sandbox tenant | The personas with their role and a note, and the schema |

## How the AI is kept honest

- **Checks decide the findings.** Detectors post candidates with check queries on the sample data. The verifier confirms or rejects the ones it reaches, and if you skip it they are reported as unverified. Limit: the detectors and the policy intent were written for this one tenant.
- **A confirmed fix is tried on a copy.** One query that showed the problem is run again on the patched copy, with one query that should still be allowed. Limit: both are single queries, so other lost access, or other wrong access left in place, goes unseen.
- **The model only writes text.** The plan, verdicts, severity and proposed changes come from code. Limit: the per-finding explanation is not checked against the proof and can be wrong.
- **The summary's digits are checked.** Runs of the digits 0 to 9 are compared with a few counts from the run, and another one brings back the template. Limit: a correct number outside those counts is dropped, and a right number under a wrong label passes.
- **Check calls pass through a guard.** It refuses a namespace other than `docs`, an operation outside three read ones, calls past 300 and calls after the kill switch. Limit: some reads of the sample data do not wait for its answer, and `GET /api/check` skips it.

![One finding with its proof queries, proposed change and re-check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/authorization-policy-reviewer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Planner and detectors]
  R --> G[Guard]
  G --> E[Check engine]
  R --> V[Verifier]
  V --> G
  R --> K[SQLite blackboard]
  A -->|explanation and summary| M[Model gateway, optional]
```

The schema uses the SpiceDB style of definitions, relations and permissions. The check engine is written for this project and handles direct and wildcard grants, group members, arrows, exclusion, intersection, loops and expiring grants. Expiry is not applied to arrow links.

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Findings store | SQLite in memory |
| Page | one static HTML file with an inline script |
| Model | optional chat-completions gateway, set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/authorization-policy-reviewer
./run.sh setup
./run.sh test
./run.sh eval     # prints the eval table, exit code is the gate
./run.sh serve    # http://127.0.0.1:8031
```

Without `LLM_GATEWAY_URL` the text comes from templates and the page says so.

## Technical details

- **Privacy:** there is no sign-in. With a gateway set, finding details, run counts and the address the request reports for the visitor go to it.
- **Sample:** 12 planted issues and 3 look-alikes, among them a public page that is meant to be public.
- **Eval:** the gate needs precision of at least 0.95, recall of at least 0.90 and no look-alike reported. With the verifier off the run reports 15 items and fails the gate. The score measures this sample only.
- **Not included:** no connection to a real permission service, and no change is written to anything but the copy.
