# Managed SOC SLA Audit

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://managed-soc-sla-audit-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A company pays an outside team to watch its security alerts, and that team reports on its own speed. This app checks the
report. It runs the contract's clock over every case, shows where the time went, and says what to claim, what to give
back, and which alerts to handle differently next month.

**Live demo: [managed-soc-sla-audit-demo.tanglement.dev](https://managed-soc-sla-audit-demo.tanglement.dev)**

All cases, people, terms and prices are invented.

![A disputed case on the provider's clock and on the contract clock](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/managed-soc-sla-audit/docs/screenshot.png)

## Try it

1. Read the top line: the provider reports **96.6%** in time, the contract clock says **84.5%**. The open case, **MC-1127**, was reported as 27 minutes. It took 7 h 57 min, because the provider stopped its clock with no question on record.
2. Open **Provider's reply** and press **Read the reply**. Four claims appear, and no ruling has moved.
3. On **MC-1150**, press **Our record agrees**. The case is withdrawn, and the credit falls from 5,700 to 3,800 USD. On **MC-1127**, press **Not in our record**. It stays contested.
4. Open **Next month's split** and tick **We have night and weekend cover**. The team's 3 hours a week now go to three alert types, and **AI assistant granted drive access** drops out. Set **Share our automation handles (%)** to 50 and it comes back.
5. Open **Letter** and press **Write the letter**. It names the seven cases still contested, and the one that was in the provider's favour.

## Screens

| Screen | What it does |
|---|---|
| Disputed cases | Each case on both clocks, the reasons, the joined log, and four contract clauses you can read another way |
| Provider's reply | Turns a pasted reply into claims to check against your own record |
| Next month's split | One change per alert type: take it back, let them contain first, ask for a correction plan, stop opening cases, or leave it |
| Letter | The letter to the provider, and the claim as CSV |
| Your data | Your own contract (YAML), monthly report and event log (CSV) |

## How the AI is kept honest

- **The model never judges a case.** It reads the provider's reply and words the letter. Fixed rules do the clock, the credit and the advice.
- **A claim must be in the text.** Each row needs an exact quote that holds the time and, for an escalation, the channel, under the right case number. Otherwise it is dropped and the reason is shown.
- **A claim changes nothing by itself.** It counts only after a person finds the same event in their own record. An instruction hidden in the reply has nothing to act on.
- **Figures belong to their case.** A letter is refused if it leaves out a contested case, gives a case a number from another one, accuses, or raises a point that belongs to Legal first.
- **It works without a model.** Word rules read the reply and a plain letter is used. The screen names which one you see.

![Claims from the provider's reply, each waiting for a check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/managed-soc-sla-audit/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: holds the month and the decisions] -->|contract, report, log| A[FastAPI]
  A --> P[Parsers] --> C[Contract clock]
  C --> R[Attainment and credit]
  C --> S[Next month's split]
  A --> Q[Reply reader] --> K[Text checks] --> B
  R --> L[Letter] --> F[Figure checks] --> B
  Q -.-> M[Language model, optional]
  L -.-> M
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, PyYAML |
| Screen | TypeScript, React 18, Vite |
| Model | Any OpenAI-compatible address, optional |
| Tests | pytest, Vitest, ruff |

## Run it

Needs Docker.

```bash
docker build -t managed-soc-sla-audit .
docker run -p 8080:8080 managed-soc-sla-audit
# with a model: add -e LLM_GATEWAY_URL=https://... and, if it needs a name, -e LLM_MODEL=...
```

## Technical details

- **Privacy:** the server stores nothing. The month stays in the browser's local storage and travels with each request. If a model is connected, it receives the pasted reply or the facts of the letter. **Reset sample data** clears your version.
- **Clock rules:** a pause counts only while a question we received is unanswered. A lowered severity counts only if no deadline had passed. An escalation by the wrong channel counts from our acknowledgement. A case with a hole in its record is never contested.
- **Next month's split:** the hours go to the set of alert types that recovers the most waiting. "Stop opening cases" needs enough quiet cases to put the likely incident rate under your limit, and never applies to critical alerts.
- **Notification dates:** if a real incident touched member data, both possible start times are shown with the dates that follow. This is a question for Legal, not advice.
- **Limits:** 1,000 cases, 12,000 events and 60 alert types a month. All clocks run day and night. Taking a type back assumes your own team would meet the same limit.
- **Tests:** rules are checked against cases worked out by hand, including broken input, a dead model address and useless model answers.
- **Not included:** sign-in, live links to a SIEM or ticket system, and sending the letter.
