# Service certificate rotation desk

[![Live demo: off](https://img.shields.io/badge/live_demo-off-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/service-cert-rotation-desk)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When a certificate between two internal services expires, they stop talking. This
app finds risky certificates in a sample estate, plans their replacement and
tests the new one before using it.

**Live demo: [switched off, source only](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/service-cert-rotation-desk)**

The services, teams and log lines are invented. Run it on your own machine to try it.

![Services ranked by certificate risk](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/service-cert-rotation-desk/docs/main.webp)

## Try it

1. Start the app (see Run it). The table ranks twelve services, with expired, revoked, expiring and weak certificates marked.
2. With entity-graph selected, press **Approve and rotate**. It stops before any change, because clients do not trust the new issuer yet.
3. Press **Publish trust bundle**, then **Approve and rotate** again. The new certificate passes a handshake and replaces the old one.
4. Press **Diagnose** on the filled-in log line. The word expired in it suggests a cause, and the certificate evidence rejects it.
5. Press **Run checks** to see the rule results for each class.

## What it does

| Part of the page | What it does |
|---|---|
| What is at risk | Ranks services by worst finding and data class |
| Rotate safely | Shows the change as a diff and rotates after approval |
| On call: why is TLS failing? | Proposes a cause for a log line about a service and checks it, though the weak-key service can return an error |
| Checks | Runs labelled cases against the rules |
| Audit | Lists recent trust and rotation actions |

## Why it is built this way

- **Findings come from data, not from a model.** They are read from each certificate, the issuer's revocation list, a policy table and a renewal label. Limit: the estate is built by the app, not scanned from a network.
- **The new certificate is tried before it is used.** After the trust bundle is published, a TLS handshake in memory must pass first. Limit: before publishing, the app reports the failure from a flag without running a handshake.
- **A rotation needs a named approver.** An empty name is refused. Limit: the field is filled in for you and the name is not checked against any login.
- **A proposed cause needs evidence.** The model, or text rules when it gives no listed cause, proposes one, and code keeps it only if the certificate facts agree. Limit: a wrong dialled name is taken from the log line itself.

![A rotation stopped at the canary before any change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/service-cert-rotation-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  E[Sample estate and throwaway CAs] --> S[Scan and rank]
  S --> P[Plan and diff]
  P --> C[Approval and canary handshake]
  C --> A[Switch and revoke old serial]
  L[Log line] --> M[Model or text rules]
  M --> V[Check against certificate evidence]
  E --> V
```

## Stack

| Part | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Certificates | cryptography and the standard library ssl module |
| Manifests | PyYAML, shaped as cert-manager Certificate files |
| Page | One static HTML page with a small script |
| Model | A chat completions gateway set by `LLM_GATEWAY_URL`, optional |
| Tests | pytest |

## Run it

You need Python 3.11 or newer. No model or key is needed.

```bash
cd projects/service-cert-rotation-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn certdesk.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Certificates:** keys and certificates are generated in memory. Nothing connects to a real cluster or certificate authority.
- **Policy:** maximum lifetime, counted in whole days, depends on the data class: 30 days for restricted, 90 for confidential and internal, 397 for public. The risk table marks a certificate as expiring inside 21 days.
- **Change:** the diff is text for review. The app does not commit it to a repository.
- **Sessions:** each page load gets its own estate, kept in memory. At most 100 are kept, and all are lost on restart.
- **Privacy:** with a gateway set, up to 300 characters of a log line naming a known service, and a visitor address, are sent to it.
- **Checks:** they score the rules and evidence, not a model.
