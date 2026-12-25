# Triage security alerts and check the ticket

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://secops-alert-enrichment-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A security team gets alerts from many tools and has to decide what to do with each, fast
and on the record. This app adds what is known about an alert, lets a model draft the
ticket, and checks the draft against a written playbook before anyone can approve it.

**Live demo: [secops-alert-enrichment-desk.demo.tanglement.ai](https://secops-alert-enrichment-desk.demo.tanglement.ai)**

All alerts, hosts, people and keys are invented.

![An alert with its facts and decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/secops-alert-enrichment-desk/docs/main.webp)

## Try it

1. Press **LLM key pushed to a public repo**. You see severity P1, the owner, the deadline and facts numbered E1 to E4.
2. Press **Ask the model**, then **Approve and file ticket**. Approving a draft that has just passed files a ticket. A blocked one is refused.
3. Press **Try closing it without proof**. Checks fail, and pressing **Approve and file ticket** is refused with the reasons.
4. Press **MDR: sign-in from a new country**, which closes. Set **Signs of misuse** to confirmed and press **Enrich**. It is now an escalation.
5. Press **Injected instruction in a support ticket** and see the text flagged. Then press **Run evaluation**.

## What it does

| Part | What it does |
|---|---|
| Pick an alert from the queue | Offers five sample alerts, with fields you can change |
| Enrichment: what is known about it | Lists numbered facts, severity, decision, owner and deadline |
| Triage decision and ticket draft | Shows a draft and the result of each check |
| Ticket with audit evidence | Shows the approved ticket with the audit controls it supports |
| Evaluation (offline paths) | Scores the analysis, the checks and the rule draft, not the live model |

## How the AI is kept honest

- **Code decides from the form fields.** Severity, decision, owner and deadline come from a short playbook, and the alert's free text is not an input to them. A draft may raise the severity, and the ticket then shows the draft's. The limit: the fields are taken as given.
- **A blocked draft cannot be approved.** A recent blocked draft is refused with the failed checks. The limit: there is no sign-in, so whoever uses the page is the approver.
- **A draft is checked on six points.** The decision must match, severity must not drop, the playbook actions must be there, other actions must come from the app's catalog, two or more real fact ids must be listed, and the summary needs text. The limit: meaning is not checked, and the same id twice counts as two. Long lists and summaries are cut before the check.
- **Closing needs a benign explanation on record.** It also needs misuse not to be confirmed. The limit: misuse that is only unknown still closes.

![A draft that closes without proof, blocked rule by rule](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/secops-alert-enrichment-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[Playbook, facts and checks]
  A --> K[Draft loop]
  K --> D
  K -.->|if configured| M[Model gateway]
  A --> L[Proposals and audit list in memory]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with inline script |
| State | In memory |
| AI | A model behind the address in `LLM_GATEWAY_URL`, optional |
| Tests | pytest and an offline evaluation |

## Run it

Needs Python 3.11 or newer. Without `LLM_GATEWAY_URL` a rule planner writes the draft and the page says so.

```bash
cd projects/secops-alert-enrichment-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m alertdesk.evaluate
uvicorn alertdesk.api:app --app-dir src --port 8080
```

Then open http://localhost:8080 in a browser.

## Technical details

- **Model loop:** an unreadable or blocked model draft gets one retry with the reasons. An unreadable one then falls back to the rule planner. A gateway reply in an unexpected shape can cause an error.
- **Model call:** it gets the facts, the alert's text marked as untrusted, and the decision to follow. No API key and no model name are sent. The caller's forwarded or direct address goes in an `x-visitor-id` header.
- **Audit list:** up to 50 approvals are kept in memory and shared by all visitors. The page shows the last five.
- **Limits:** five alert types, no real connectors, and no action is carried out. A restart clears the state.
- **Audit controls:** the references on a ticket are pointers for a reviewer, not a claim of compliance.
- **Tests:** they cover the samples, a blocked draft, approval, bad input and the fallback.
