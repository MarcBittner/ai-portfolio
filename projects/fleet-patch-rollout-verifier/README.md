# Fleet patch rollout verifier

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fleet-patch-rollout-verifier.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A security update is only done when the fixed software is what actually runs. This app rolls an
update across a pretend server fleet in stages, then checks what the install agents reported
against the state of each server.

**Live demo: [fleet-patch-rollout-verifier.demo.tanglement.ai](https://fleet-patch-rollout-verifier.demo.tanglement.ai)**

All hosts, accounts and tenants are invented, and the rollout is simulated.

![The verifier after a rollout, showing reported and verified shares](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fleet-patch-rollout-verifier/docs/main.webp)

## Try it

1. Press **Try all at once**, then **Approve plan**. It is refused, because one wave would patch the whole fleet.
2. Press **Plan staged rollout**, **Approve plan**, then **Run all waves**. You see five waves, a small canary first.
3. Press **Verify**. The agents report 92.9% patched, the check finds 73.2%, and five findings explain the gap.
4. On the FIPS_DRIFT finding, open **Proposed change**, press **Approve**, then **Run simulated apply**. The verified share rises to 78.6%.
5. On the STALE_TEMPLATE finding, open **Proposed change** and press **Approve**. It is refused as too large. Approve the two-host canary under it instead.

## Screens

| Tab | What it does |
|---|---|
| Rollout | Plan, approve and run the waves, verify, explain findings and apply fixes |
| Fleet | One coloured tile per host, with its state on hover |
| Evidence | Four indicators, open action items (POA&M), a JSON record and a monthly summary |
| Eval | Scores on seeded fleets, next to a view that trusts the agents |
| Audit and ops | A log of plans, approvals and applies, plus counters |

## How the AI is kept honest

A model only rewords findings and the monthly summary.

- **A model reply is checked before it is shown as the answer.** Numbers and host ids must come from the computed facts, and set keywords must appear. The limit: number words pass, and so does "Tenant t5 has no FIPS problem".
- **A failed check shows the built-in text.** So does a gateway that is not set. The limit: a gateway reply with no choices or null content gives a server error.
- **The plan is refused when a wave is too wide.** The server rejects approval if a wave holds more than 35% of hosts, or more than half of one tenant's appliances. The limit: the maintenance window times are labels, and waves run when pressed.
- **Agent reports are not treated as proof.** Verification also looks at the running version, FIPS crypto mode and the age of the evidence. The limit: both views come from one simulated record, and the stale golden image is read from the flag the generator planted.
- **A fix needs approval, and a large one is refused.** The server blocks an apply that was not approved, and blocks approval above 12% of hosts. The limit: there is no sign-in, and the image canary leaves its finding open.

![Findings with their hosts and a proposed change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fleet-patch-rollout-verifier/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Static page] --> A[FastAPI app]
  A --> E[Engine]
  E --> W[Wave plan and runner]
  E --> V[Verification and findings]
  E --> R[Proposed changes]
  E --> K[Reply check]
  E -. optional .-> M[Model gateway]
  E --> S[In-memory state and audit]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn and Pydantic |
| Page | One HTML file with its own script, no build step |
| Storage | Memory only |
| AI | Optional, through an HTTP gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and an offline evaluation |

## Run it

You need Python 3.11 or later. Run these from the repository root.

```bash
cd projects/fleet-patch-rollout-verifier
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m rollout.evaluate
uvicorn rollout.api:app
```

Open the address uvicorn prints. Without a gateway, **Explain** shows the built-in text and says the model could not be reached. A Dockerfile is included.

## Technical details

**Data.** A seeded generator makes 36 single-tenant appliance hosts and 24 shared-service hosts in four accounts. Four hosts do not use the library, so 56 are in scope. It plants five problems: an unreachable package repository, a service not restarted, FIPS mode off, a silent inventory collector and an old golden image.

**Rollout.** Waves add up to about 5%, 20%, 45%, 70% and 100% of hosts. The canary has at least three. A wave with 40% or more failed hosts halts the rollout. Tick **inject a bad patch into the next wave** to see it.

**Findings.** Failed checks are grouped by account, service, tenant or region, and a group needs two or three hosts.

**Evaluation.** On four development and four other seeds it finds 20 of 20 planted problems in each set. A view that trusts the agents finds 4 of 20. The same author wrote the generator and the checks.

**Privacy.** The prompt holds the computed facts. The forwarded-for address of the request, or else the caller's, goes to the gateway as `x-visitor-id`.

**Limits.** State is kept per browser tab, in memory, for up to 200 sessions, and resets on restart. The record is loosely modelled on OSCAL, is not checked against a schema, and the indicator names are illustrative.

**Not included.** Real hosts, real probes, a database.
