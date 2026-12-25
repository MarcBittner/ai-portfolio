# Delivery Pipeline Policy Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://secure-delivery-policy-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Security checks in a build pipeline can block a developer for no good reason, or miss a real
risk. This app shows what the checks cover, tests a stricter setting against past builds, explains a blocked push and handles exceptions.

**Live demo: [secure-delivery-policy-desk.demo.tanglement.ai](https://secure-delivery-policy-desk.demo.tanglement.ai)**

The company, its repositories, builds and findings are invented.

![Coverage of repositories against six kinds of security check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/secure-delivery-policy-desk/docs/main.webp)

## Try it

1. Press **1. What is covered**. A table of repositories against six checks marks what is covered, failing or missing.
2. Press **2. Roll static analysis to block**. The replay is run without and then with one suppression for a noisy rule. The final verdict is to promote.
3. Press **3. A blocked push**. Two secrets are reported with file, line, a masked value and what to do.
4. Press **4. Exceptions**. One request is rejected as too long, a critical one is escalated and one is approved.
5. Press **5. A fix pull request** for a dependency fix with a regression test, review note and rollback.

## What it does

| Part of the page | What it does |
|---|---|
| Coverage | Repositories and delivery paths against the six checks |
| Policy and rollout | Replays 60 recorded builds under a new setting |
| Push protection | Reports secrets found in a diff |
| Exceptions | Approves, rejects or escalates a request, with an audit trail |
| Dependency fix | Writes a proposed version bump from invented lockfiles |
| Metrics | Finding age, fix time, false blocks, build delay and bypasses |

## How the AI is kept honest

- **Code makes each verdict; the model only words messages.** The model is off unless you tick the box. It can word a block message or a pull request description.
- **The check on model text is narrow.** A block message has to contain each file name, and a fix description the advisory and new version. Wrong advice that does so can pass.
- **Apply takes a stricter setting only if its replay passes.** The limit is 3 percent false blocks and 2 extra minutes a build, on 60 invented builds. Reset returns to the starting modes without a replay. With the suppression box ticked, applying saves the setting but not the suppression.
- **A proposed fix is validated.** A change to the workflow file, a dropped required check or a missing rollback is reported. The check runs on proposals written by this code.
- **Exceptions need a listed owner and a reason.** A new request on a listed high finding gets at most 14 days. A request with no finding states its own severity, so the day limits can be avoided.

![A rollout verdict comparing builds before and after the change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/secure-delivery-policy-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Invented findings and builds] --> P[Policy and replay] --> U[Page]
  D[Diff] --> S[Secret patterns] --> U
  R[Exception request] --> X[Exception rules] --> U
  L[Lockfiles and advisories] --> A[Fix proposal and checks] --> U
  U -->|if ticked| M[Model gateway] --> C[Narrow text check] --> U
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| API | FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Data | An invented company written into the code |
| Model | A gateway set with `LLM_GATEWAY_URL`; templates without it |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. No model or key is needed.

```bash
cd projects/secure-delivery-policy-desk
./run.sh setup
./run.sh test
./run.sh eval      # exits 1 if the gate fails
./run.sh serve     # port 8047 unless PORT is set
```

## Technical details

- **Secret scanner:** patterns for a few token types, private key headers and password assignments. A line containing a placeholder word such as "example" is skipped, even if it holds a real key.
- **Exceptions:** the replay ignores them unless you tick the suppression box, which drops rules excepted 3 or more times across 2 or more repositories.
- **State:** modes and exceptions are kept in memory and shared by all visitors.
- **Privacy:** ticking the box can send finding details and the visitor's network address to the model gateway. Matched secrets are masked, but file paths go as typed.
- **Eval:** expected answers were typed by hand for the policy, exception and fix cases.
- **Not included:** connections to a real code host, scanner or cloud, or sign-in.
