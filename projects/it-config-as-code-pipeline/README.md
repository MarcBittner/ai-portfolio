# IT settings as code, with checks

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://it-config-as-code-pipeline.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

IT teams often change sign-in and laptop settings by clicking in admin consoles, and can
lock people out by accident. This app checks proposed changes as pull requests,
says who it would affect, and shows edits made directly in a console.

**Live demo: [it-config-as-code-pipeline.demo.tanglement.ai](https://it-config-as-code-pipeline.demo.tanglement.ai)**

The company, people and certificates are invented. No real admin console is contacted.

![A pull request that may only go to a pilot group](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/it-config-as-code-pipeline/docs/main.webp)

## Try it

The demo state is shared between visitors. Press **Reset demo** to start clean.

1. The page opens on **Require security keys for all admins**, marked for a pilot ring: 3 of 12 admins have no key.
2. Press **Open file sharing so a vendor can upload**. It is blocked: it breaks the security baseline and does not say how to undo it.
3. Press **Shorten sessions from 12 hours to 8**. Choose marco, the author, and press **Approve and merge**: refused. Choose priya and press it again: merged.
4. Press **Explain to non-engineers** for a short notice for non-engineers.
5. Open **Drift** and press **Revert to Git** or **Open as pull request**. Then look at **Expiry**, **Audit log** and **Eval**.

## Screens

| Screen | What it does |
|---|---|
| Pull requests | Checks a change, shows the plan and who is affected, takes an approval |
| Drift | Settings that differ between Git and the consoles |
| Expiry | Certificates and a domain: days left, what breaks, owner, runbook |
| Audit log | Merges, pilot approvals and reverts, chained by hash |
| Eval | Labelled cases against the check rules |

The checks cover ten settings across Okta, Jamf, Intune and Google Workspace.

## How the AI is kept honest

- **Code decides, the model only writes the notice.** Verdicts come from written rules on the schema, a security baseline, a rollback note and lockout impact. Limit: the rollback note check looks at length, not meaning.
- **The notice is checked.** Before model text is accepted, code compares its digit runs with the facts and looks for phrases that call a blocked change safe and for words about undoing. Limit: it compares characters, not meaning.
- **A blocked change is not merged.** The server runs the checks again on a merge request. Limit: names are not verified, so editing the author field gets round the self-approval rule.
- **Lockouts are counted before rollout.** New security keys, a higher macOS floor and a zero grace period are counted against the sample fleet. Limit: other changes have no impact count.
- **A staged change leaves settings alone.** Approving for the pilot ring only writes a log entry. Limit: no pilot is run.

![Drift between Git and the admin consoles](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/it-config-as-code-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[review.py: checks]
  A --> V[evaluate.py: labelled cases]
  V --> R
  V --> P
  V --> E
  A --> E
  P --> E
  A --> P[pipeline.py: approval, drift, log]
  P --> R
  R --> E[estate.py: sample company]
  A --> N[narrate.py: notice and check]
  A --> M[gateway.py]
  M -.optional.-> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn, one static HTML page |
| State | In memory, rebuilt on restart |
| AI | Optional chat-completions gateway, called with the standard library |
| Tests | pytest, ruff and a labelled evaluation |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/it-config-as-code-pipeline
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
python -m ruff check src tests
pytest -q
python -m itcac.evaluate
uvicorn itcac.api:app --port 8080   # open http://127.0.0.1:8080
```

For a model-written notice, set `LLM_GATEWAY_URL` to a gateway that accepts
chat-completions requests. The request sends no key and no model name.

## Technical details

- **Privacy:** pull requests you merge and reverts you make appear in the shared log. With a gateway set, it receives the title, planned settings, verdict, failed checks, rollback note and the first `x-forwarded-for` address.
- **Model failures:** with no gateway set, the page shows the facts written by code. Some replies with no text leave the job pending until the page gives up.
- **Data:** `estate.py` holds the settings, console edits, a sample fleet, four certificates and a domain registration.
- **Evaluation:** 17 labelled pull requests and the planted console edits. They were written with the rules, so they catch regressions and do not measure coverage.
- **Not included:** real vendor APIs, verified identities and scheduled drift checks.
