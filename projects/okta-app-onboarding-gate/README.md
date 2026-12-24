# App onboarding gate for company sign-in

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://okta-app-onboarding-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Someone wants to connect a new app to the company's sign-in system. This desk checks the request
against written security rules and says approve, change or block. It also finds settings that
drifted, accounts that should be closed and changes that would lock people out.

**Live demo: [okta-app-onboarding-gate.demo.tanglement.ai](https://okta-app-onboarding-gate.demo.tanglement.ai)**

The company, its people and its tokens are invented. Nothing real is read or changed.

![An app request with its verdict and checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/okta-app-onboarding-gate/docs/main.webp)

## Try it

1. On **App onboarding**, press **Check the request**. The payroll portal gets APPROVE with no failed checks.
2. Pick the data notebook, then the batch runner, and check each. Both are blocked. The batch runner's cloud secret is 211 days old.
3. Open **Drift** and press **Check the tenant against the baseline**. Eight findings appear. Press **Write ticket** on one and see whether the text passed its check.
4. Open **Change gate** and press **Require phishing-resistant sign-in (WebAuthn only) for every app**: 7 of 15 accounts would be locked out. The push-only change is blocked.
5. Open **Token debugger** and press **Diagnose** on the sample already picked, a failed login. It names an issuer with a trailing slash and the fix.

## Screens

| Screen | What it does |
|---|---|
| App onboarding | Checks one of three app requests and writes an app config, a short Terraform file and a log-search alert |
| Drift | Compares the live settings with the baseline kept as code |
| Lifecycle | Turns joiners, movers and leavers into account operations |
| Change gate | Shows who a proposed sign-in policy would lock out |
| Token debugger | Says why a SAML or OIDC login fails |
| Eval | Scores on labelled cases, next to a plain comparison |

## How the AI is kept honest

- **Verdicts come from written rules.** The model only drafts tickets for findings, gate changes and failed sample logins.
- **One serious failure blocks a request.** Lesser failures alone ask for changes. The gate trusts what the request declares; the CI check is a yes or no field.
- **A change that locks out an emergency admin account is blocked.** This covers the two such accounts in the sample tenant, for factor and device rules.
- **A ticket is marked rejected when it adds a number in digits or a known kind of account name.** It must also mention the subject or verdict. Wrong wording and other invented names can pass.
- **The token debugger does not verify signatures.** It checks that one is present, and for OIDC the algorithm and key id. A passing result is not proof that a token is genuine.

![A policy change that would lock people out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/okta-app-onboarding-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Rules: onboarding, drift, lifecycle, gate, tokens]
  R --> D[Sample tenant in code]
  A -->|Write ticket| M[Model gateway] --> C[Ticket check] --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file with inline script |
| Data | sample tenant in code, no database |
| AI | An external model gateway, or the code's own text |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer. Run these from the project folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m itgd.evaluation
uvicorn itgd.api:app --port 8042
```

## Technical details

- **Onboarding checks:** SAML signing, audience and reply address; OIDC redirect addresses, implicit flow and PKCE; owner, provisioning, sign-in factors, cloud identity, secret age, Kubernetes and CI.
- **Change gate:** a lockout of more than 10% of active accounts means the change is staged.
- **Leavers:** an account still active more than one day after the leave date is flagged late.
- **Own token:** you can paste one. SAML with a DOCTYPE is refused.
- **Model use:** set `LLM_GATEWAY_URL`. If it is unset or cannot be reached, the page says the model was not used. The facts and an address read from the request are sent to it.
- **Eval:** 16 drift snapshots, 15 token samples, 4 lifecycle events and 4 gate verdicts. The cases were written alongside the rules, so the scores do not show how it would do on a real tenant.
- **State:** counters and ticket jobs are in memory and shared by all visitors.
- **Not included:** a connection to a real sign-in or log system, applying changes, sign-in to the desk and custom app requests.
