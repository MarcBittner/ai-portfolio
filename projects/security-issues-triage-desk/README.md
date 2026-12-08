# Security issues triage desk

A security issues board that does the daily work of the person who runs it. New findings are scored against a written rubric, tickets that are not ready for handoff are stopped at an analysis gate, overdue and stalled tickets are escalated to the right level, the board is checked for duplicates and missing owners, and a monthly rollup is written from the numbers.

Live demo: https://security-issues-triage-desk.demo.tanglement.ai

All tickets are synthetic: twelve findings from scans, audits and a bug report, with realistic gaps.

## Try it (about 3 minutes)

1. **Board.** The counts by tier, overdue tickets, tickets nobody has accepted and tickets whose due date moved. Click SEC-104: no root cause, no owner, no due date.
2. **Triage a finding.** Pick "Public bucket with customer exports". The rubric scores exploitability, blast radius, data sensitivity, audit linkage and control gap, gives a tier and a due date, and says whether to raise or lower what the reporter said. Pick "Stale test account": the reporter said High, the rubric says Low. Press the model button for a two-sentence defence of the call.
3. **Analysis gate.** Choose SEC-112 and press the model button. The ticket fails on all four required items and the model drafts a note to the reporter listing them.
4. **Escalation and hygiene.** Every escalation names its trigger and who gets it (the executive sponsor for an overdue Critical). SEC-101 and SEC-104 are flagged as probable duplicates.
5. **Guardrails.** Cloud findings that a preventive rule can stop for good, with the rule.
6. **Monthly rollup.** The narrative is written from the board's figures. A draft that contains a figure that is not on the board is rejected and the plain template is shown instead.

## Why it is built this way

- **Code decides, the model phrases.** Scores, tiers, due dates, gate checks, escalation triggers, duplicate detection and metrics are plain tested code, so a priority can be defended to the owner. The model only writes the explanation.
- **A draft is checked before it is shown.** Every figure and ticket id in model text must exist in the board data. If not, the template text is shown and the rejected draft stays visible.
- **Honest labels.** Every generated text says whether the template or a model wrote it and which gateway tier answered. With no model at all the whole desk still works.

What it does not do: connect to a real issue tracker, learn from overrides, or read tickets in free text (the finding's facts are entered as fields).

## Run it

```
pip install -e ".[dev]"
uvicorn triagedesk.api:app --port 8080
pytest -q
```

Set `LLM_GATEWAY_URL` to enable the model buttons.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, no database (seed data in memory, board date fixed at 2026-12-01 so results are repeatable).
- **Rubric (`rubric.py`):** five dimensions scored 0 to 3, weights 3/2/2/2/1, normalised to 0-100. Tiers: Critical 85+, High 60+, Medium 35+, Low below. Due dates by tier: 7, 30, 90 and 180 days. Exploitability is raised one step for internet exposure and lowered one for isolated systems.
- **Analysis gate:** root cause present, remediation at least eight words and not generic, at least two named systems or teams, acceptance criteria of eight words with a verifiable term.
- **Escalation triggers:** overdue Critical to the executive sponsor; due date moved without a logged reason to assurance leadership; not accepted five days after handoff or overdue to the assignee's manager.
- **Duplicates:** title token overlap of 0.6 or more among open tickets.
- **Model path:** `gateway.py` calls the shared LLM gateway with a temperature of 0 and short outputs; `api.draft` applies the figure and ticket-id checks.
- **Deploy:** one container, `$PORT`, `GET /health`, 256 MB (`oracle.conf`).
