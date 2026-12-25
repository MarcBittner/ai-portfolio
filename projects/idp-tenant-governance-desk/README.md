# Identity Tenant Governance Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://idp-tenant-governance-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Whoever runs a company's staff sign-in system has two worries: settings drift without anyone
noticing, and one rule change locks people out. This app compares the settings with the agreed
ones, lists the account changes HR events call for, and shows who a new rule would shut out.

**Live demo: [idp-tenant-governance-desk.demo.tanglement.ai](https://idp-tenant-governance-desk.demo.tanglement.ai)**

The company, its people, apps and sign-in tokens are invented. Nothing real is read or changed.

![Drift findings for the invented tenant](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/idp-tenant-governance-desk/docs/main.webp)

## Try it

1. On **Drift**, press **Check the tenant against the baseline**. Eight findings appear, one of them an AI agent holding permissions it should not have.
2. On that agent finding, press **Write ticket**. When a model writes a draft, you see it with the check result. With no gateway set, the page says the model was not used.
3. Open **Lifecycle** and press **Reconcile HRIS against the IdP**. It lists a joiner, a mover, a leaver and an account with no HR record.
4. Open **Change gate** and press **Make push approval the only factor and retire hardware keys**. The verdict is "block": both emergency accounts would be locked out.
5. Open **Token debugger** and press **Diagnose**. The preselected sample fails on an issuer with a trailing slash, and the likely cause is explained.

## Screens

| Screen | What it does |
|---|---|
| Drift | Compares live sign-in policies, apps, API tokens and AI agent grants with the baseline |
| Lifecycle | Turns HR events into account operations written in the style of SCIM, the provisioning standard |
| Change gate | Simulates a proposed policy against the active accounts and gives a verdict |
| Token debugger | Checks a SAML or OIDC login token; for each failing built-in sample it names the cause |
| Eval | Scores the rules on labelled cases, with simpler baselines for drift and token checks |

## How the AI is kept honest

- **The verdicts come from code.** Python rules produce the findings, operations, gate verdicts and token results. The model is only asked to phrase a ticket. The rules have limits: an app or policy that exists live but not in the baseline is not flagged.
- **A model draft is checked before it is marked as passed.** Its digits must appear in the facts the code supplied and the draft must contain a key term such as the subject or verdict. Number words and people's names are not checked, and a rejected draft with text is still shown, marked "Rejected".
- **A change that locks out an emergency account gets "block".** Otherwise, locking out more than 10% of the 15 active accounts gets "stage", with a rollout plan. The simulation covers sign-in factors and managed devices. For the session-length change it locks out nobody.
- **The desk runs without a model.** With no gateway set, or a gateway that answers from its offline tier, the findings and their code-written text are unchanged. A broken reply, such as one with no choices, is not handled: the page waits, then gives up.

![The change gate blocking a change that would lock out the emergency accounts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/idp-tenant-governance-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Rules: drift, lifecycle, gate, tokens]
  T[Invented tenant in code] --> R
  A --> N[Ticket prompt and check]
  N -->|chat completions request| G[Model gateway, optional]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file with inline script |
| Data | Python constants, no database |
| AI | Optional gateway named in `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m itgd.evaluation
uvicorn itgd.api:app --port 8080
```

Then open port 8080 in a browser. For model-written tickets, set `LLM_GATEWAY_URL` first. The app sends it no API key and no model name, so it has to be a gateway that needs neither.

## Technical details

- **Privacy:** a ticket request sends the gateway facts about the invented tenant and an `x-visitor-id` header, taken from the forwarded-for header or else the caller's address. Text you paste into the token debugger is checked by the server and is not sent to the model.
- **Token checks:** issuer, audience, expiry and more. Signatures are not verified cryptographically: a made-up signature value passes. SAML with a DOCTYPE or over 8,000 characters is refused, and so is a JWT over 4,000 characters.
- **Bad input:** a JWT with a text expiry date gets a server error instead of a finding.
- **State:** the tenant is fixed in code, dated 2026-12-08. Counters and ticket jobs live in memory and reset on restart.
- **Eval:** `python -m itgd.evaluation` exits with an error if drift precision or recall, token accuracy, lifecycle recall or a gate verdict drops. The cases were written alongside the rules, so a full score shows the rules are consistent, not how they would do on a real tenant.
- **Not included:** a real identity provider, a login, or applying changes.
