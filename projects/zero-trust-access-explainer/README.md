# Zero-Trust Access Explainer

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://zero-trust-access-explainer.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company wants to replace one VPN that reaches everything with access checked for each
person and application. This app drafts that policy for an invented customer,
tests it against recorded use, finds what blocks a pilot and says whether to go on.

**Live demo: [zero-trust-access-explainer.demo.tanglement.ai](https://zero-trust-access-explainer.demo.tanglement.ai)**

All customers, people and session records are invented.

![A customer picked, with the success criteria and the go or no-go result](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/zero-trust-access-explainer/docs/main.webp)

## Try it

1. Press **1. Clean customer: plan passes the validator**. The criteria, the simulated impact, the risks and the policy appear. Pairs of user and resource that can connect fall from 344 to 123, and the policy is ready.
2. Press **2. Broken integration: diagnose, then fix**. The policy is blocked. The diagnosis traces three apps that will not open to one name lookup fault.
3. Press **Apply this fix in the simulation and re-run**. The probes pass and the policy turns ready.
4. Press **3. A deal-breaker: disqualify early**. Devices that cannot run a client and unsupported protocols such as multicast lead to Disqualify early.
5. In the list of audiences pick one and press **Explain** for a short summary.

## Screens

| Screen | What it does |
|---|---|
| Evaluate a customer | Three invented customers, their criteria, impact, risks, policy, diagnosis and explanation |
| Eval | 12 labelled scenarios, with expected and found causes, and the verdict and readiness reached |

## How the AI is kept honest

- **The model does not decide the result.** Access, readiness, faults and the verdict come from Python functions, and the model is asked only to phrase them. The limit: its wording can still be wrong or unclear.
- **A reply with a new number written in 0 to 9 is thrown out.** The template is shown instead, as it is for a reply over 600 characters. The limit: runs of digits are compared, so a new figure built from known numbers, a number spelled as a word or a true number used wrongly gets through.
- **Ready needs two things.** The validator must pass on the policy text shown, and the verdict must be to proceed. The limit: both rest on invented data.
- **A written deal-breaker settles the verdict.** An unmet one gives Disqualify early. The limit: the criteria and deal-breakers are fixed in the code.
- **The demo works with no model.** Without a gateway address a template writes the explanation, and the tests do not call a hosted model.

![A generated policy beside the checks of the validator](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/zero-trust-access-explainer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> E[Policy, replay, diagnosis, verdict]
  E --> D[(Invented customers in code)]
  A --> M[Explanation and number check]
  M -.-> G[Optional model gateway]
  A --> V[Eval scenarios]
```

## Stack

| Layer | Choice |
|---|---|
| API | Python, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file with its own script |
| Model | Optional, through a gateway set by `LLM_GATEWAY_URL` |
| Data | Python dictionaries, no database |
| Tests | pytest, and Ruff for lint |

## Run it

Needs Python 3.11 or newer. The second command serves on port 8040.

```bash
pip install -e ".[dev]"
uvicorn ztaccess.api:app --port 8040
```

Run `pytest` for the tests.

## Technical details

- **Policy:** JSON text that denies by default, with one rule for each resource. Each rule asks for MFA, and sensitive resources also ask for an encrypted, protected and patched device.
- **Validator:** reads the text, then checks its shape, default deny, references, coverage, wildcard grants and the replay of observed sessions.
- **Eval:** the scenarios are the invented customers, most with a fault added by hand. It tests diagnosis, verdict and readiness, not real customers.
- **Privacy:** with a gateway set, the caller's address, or the first entry of a forwarded-for header, is sent to it with each explanation.
- **Not included:** a real identity provider, device checks, a live network and sign-in.
