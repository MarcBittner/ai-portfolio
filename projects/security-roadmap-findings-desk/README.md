# Security roadmap and findings desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://security-roadmap-findings-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Whoever leads security for a school sign-on service must decide what to fund this quarter and
show that findings from a penetration test are really fixed. This app ranks the spending,
tracks findings to a retest, and lets an AI suggest a triage that a person decides on.

**Live demo: [security-roadmap-findings-desk-demo.tanglement.dev](https://security-roadmap-findings-desk-demo.tanglement.dev)**

All data is invented.

![The roadmap for the quarter above the list of findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-roadmap-findings-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. It shows 7 open findings, 3 of them past their deadline, and says what to ask leadership for.
2. Move the **Engineer-weeks available** slider to 40. The text above changes to say the plan covers every open finding.
3. Click the PT-101 row and press **Draft triage with AI**. You see the text with the email and session token masked, then the proposal and three checks. Choose a name in **Reviewer** and press **Accept proposal**. If a check failed, accepting needs a note of at least 15 characters.
4. Still on PT-101, choose **S. Haddad** in **Owner** and press **Assign owner**, then **Fix shipped**. Choose **S. Haddad** in **Retest by** and press **Retest passed**: refused. Choose **External tester** and press it again: the finding is verified closed.
5. Click PT-103. Choose **Security director** in **Risk decision by**, type a reason of at least 15 characters and press **Accept risk for 60 days**: refused. Choose **VP Engineering** and press it again: accepted, with an end date.

## What it does

| Part | What it does |
|---|---|
| Roadmap this quarter | Ranks investments by open exposure removed per engineer-week, and shows which are funded and which wait |
| Penetration-test findings | Lists each finding with severity, owner, due date and status |
| Follow through | Assigns an owner, records the fix and the retest, escalates late items, records accepted risk |
| AI-assisted triage | Masks the evidence, shows a proposal and its checks, and waits for a reviewer |
| Decision record | Lists recent steps with the name logged for each, newest first |

The ranking picks the best remaining ratio one at a time and skips what no longer fits. It is not always
the best mix: with 14 weeks it covers 98 exposure points where another pick would cover 120.

## How the AI is kept honest

- **Known formats of personal data and secrets are masked before sending.** Patterns replace email addresses, STU- number ids, capitalised names right after "name=", and some "Bearer", "AKIA" and "sk_" key formats. A name, address or key written another way can pass through, wholly or in part.
- **The proposal changes nothing on the finding until an engineer accepts it.** Drafting stores the proposal and a log line. Accepting copies its severity, fix and retest onto the finding. There is no sign-in, so the name is whatever you pick from the list.
- **Code checks each proposal** for the quoted evidence word for word in the sent text and a severity below the current one. A very short quote can pass the first check. On a finding neither closed nor risk-accepted, a 15-character note accepts a failed check, and a lower severity then applies.
- **A fix is not closure.** The retest is refused when the tester is the owner recorded at the time the fix shipped. It relies on honest name picking.
- **Accepting a risk is limited.** Only two business roles can, with a reason, for up to 90 days, and not while the finding is rated critical. The app records the end date but does not reopen the finding when it passes.

![The AI triage panel for one finding](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-roadmap-findings-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[Desk: rules and ranking, in memory]
  A --> T[Triage: mask and check]
  T -->|chat request| M[Model endpoint, optional]
  T -->|no endpoint or failed call| P[Written playbook]
  S[Invented findings and investments] --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic and Uvicorn |
| Page | One HTML page with an inline script, no build step |
| AI | Optional chat completions endpoint, set with `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/security-roadmap-findings-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn secdesk.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** state is shared by the visitors of one server and is lost on restart. A request to the model carries the masked finding and, in a header, the caller's network address as the server sees it.
- **The model:** the request is OpenAI-style, with no key and no model name. With no endpoint set, or when the call times out, returns an error status or gets a message with no JSON object in it, the playbook answers and the page says so. Some broken replies, such as null message content, give a server error.
- **Deadlines:** 15 days for critical, 30 for high, 90 for medium and 180 for low, counted from discovery against a fixed date in the data.
- **Tests:** capacity limits, closure and risk rules, masking, and a bad model reply.
- **Not included:** sign-in, database, scanner imports.
