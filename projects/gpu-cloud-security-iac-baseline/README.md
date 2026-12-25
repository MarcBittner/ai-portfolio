# GPU Campus Security Baseline

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gpu-cloud-security-iac-baseline.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team running a GPU data centre needs to know when a setting has become unsafe, and what a
fix would break. This app checks a made-up campus against rules, tests each fix, and waits for
a person to approve one.

**Live demo: [gpu-cloud-security-iac-baseline.demo.tanglement.ai](https://gpu-cloud-security-iac-baseline.demo.tanglement.ai)**

The data is synthetic and applies are simulated.

![Findings and drift report for the sample campus](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gpu-cloud-security-iac-baseline/docs/main.webp)

## Try it

1. Press **Analyze**. You see five findings, each marked as a hand edit or a module defect, and a drift report listing four changes.
2. Press **Open** on the first finding, where tenant ranges can reach the server management network. Three fixes appear. The one that removes each rule to that network is marked as blocked. Press **Show diff** to read a change.
3. Press **Approve** on the blocked fix and read the refusal. Then type at least two characters in the **approver name** box and press **Approve** on the recommended fix. The finding clears and an audit log entry appears.
4. Open **2. Bring up a campus**. Press the button for Module 1.5.0: the run stops at the policy tests. Press the one for Module 1.4.1: the run fails its check after the first apply and reports a rollback.
5. Open **3. Policy tests** and **Eval**.

## Screens

| Screen | What it does |
|---|---|
| Review a campus | Findings, drift report, fix options with a diff, approval and audit log |
| Bring up a campus | Three scripted runs for a second campus: one completes, one stops, one rolls back |
| Policy tests | Fixtures that should trip a rule, and decoys that should not |
| Eval | Scores for the rules and fixes against a stored answer key |

## How the AI is kept honest

- **Code decides and the model rewords.** Plain functions produce the findings, fix options, gate results and ranking. A model is asked only when you press **Explain with model**. Its reply is dropped if it contains a run of digits that the facts lack, runs over 600 characters, or uses "was" or "were". The limit: meaning and spelled-out numbers are not checked, so "Fifty hosts" passes where the facts say 20.
- **A fix is tested before it is recommended.** Each option is applied to a copy of the campus and the rules run again. The recommended one passes the gate, clears the finding and adds no new finding. The limit: a fix that passes the gate but leaves the finding in place can still be approved.
- **The server refuses a blocked fix.** A fix is blocked if its host figure is over 50, its tenant figure is over 1, or it is marked as not reversible. The limit: tenant figures and reversibility are typed into each option, so the added deny rule counts no tenant, and the staged patch fix counts only its first wave of 20 hosts.
- **An approval needs a typed name.** It must have two characters after spaces are trimmed, and each decision is linked to the one before by a hash. The limit: there is no login, so the name is whatever the visitor types, and no code re-checks the hash chain.
- **Some faults show only after apply.** The third run adds a route after the planned state has passed. The same rules then run on what is deployed, and the run reports a rollback. The limit: the fault is planted by the code and nothing real is deployed.

![Fix options for the exposed management network, one blocked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gpu-cloud-security-iac-baseline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Campus state built in code]
  S --> R[Rules and drift check]
  R --> O[Fix options, re-test and gate]
  O --> L[Approval and audit log in memory]
  A --> P[Staged campus runs]
  A -.->|Explain with model| G[Optional model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11+, FastAPI, Pydantic, uvicorn |
| Page | One static HTML file |
| Rules | Python functions over dictionaries; fix diffs shown as configuration text |
| AI | Optional chat completions gateway, called with the standard library |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/gpu-cloud-security-iac-baseline
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn secbase.api:app --port 8060   # open http://127.0.0.1:8060
```

Set `LLM_GATEWAY_URL` to a gateway with a `/v1/chat/completions` route to get model-written notes. The app sends no API key and no model name.

## Technical details

- **Privacy:** the browser makes a random session id. Decisions are held in memory for up to 300 sessions, with the last 200 audit entries each, and are lost on restart. **Explain with model** sends the computed facts and a visitor address, from the forwarding header or the connection, to the gateway.
- **Data:** `site.py` generates the campus, then adds four hand edits.
- **Rules:** seven, from network exposure to patch age and missing alerts.
- **Tests:** `python -m secbase.evaluate` rewrites `eval-report.md` and exits with an error below its floors.
- **Scores:** the answer key was written next to the rules, so they catch regressions, not real-world accuracy.
- **Not included:** no real Terraform is read and no cloud or host is touched.
