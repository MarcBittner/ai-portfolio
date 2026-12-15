# luthor-demo: marketing review desk

A workflow demo for firms that must review marketing against policy before it goes out. It keeps the claim-by-claim reviewer and adds three things: precedent reuse, legal escalation and an exam-ready record. All firms, funds, people and rules are fictional; the policy sections are firm-policy sections with a configurable citation field, not real regulation text.

## Why this fits Luthor

Luthor reviews marketing and investor material against policy before distribution, reuses approved language and past decisions, escalates high-risk claims to legal, and keeps an audit trail of sign-offs that can be exported for exams. This demo is that loop in miniature, built the way the second engineer on the team would build it: a backend with explicit data models and workflow rules, an LLM kept behind the same checks as a human, and a record that proves itself.

## Three screens

1. **Review queue.** Five assets (fund flyer, fact sheet, pitch book page, social post, SMS) with status, owner, reviewer, open-flag count and legal status. Marketing submits; compliance reviews.
2. **Claim review with precedent.** Each flag cites its policy section, quotes the words, and offers wording "approved before" with use count and who used it. One click applies it, and the same checks run again: a precedent that no longer passes (the SMS has no past-performance line) is refused and the refusal is audited.
3. **Legal and record.** High-risk or unwaivable flags go to a legal queue. A decision states an interpretation that applies to later assets (and can offer approved wording). The hash-chained audit trail exports as CSV and PDF; an exported CSV can be verified, and edits or truncation are caught.

## Try this (about 3 minutes)

See the box on the page. Short version: open A-101, apply P-1 as compliance, open A-105 and watch P-6 get refused, escalate A-104 claim 1, rule on E-1 as Legal, reopen A-104, export the CSV and verify it.

## Where AI is used, and where tested code decides

AI: only the optional "Propose wording" button, when `LLM_GATEWAY_URL` is set. Its output is judged by the same checks plus a no-invented-numbers rule. Tested code decides everything else: the rule checks (scored on 22 labelled sentences, `/api/eval`), precedent matching, sign-off, legal scope, and the audit chain.

## Technical details

- Python 3.11, FastAPI, plain JavaScript front end. State is in process memory, seeded at start, and `POST /api/reset` restores it. `/health` returns 200.
- The posting's stack is Rails, React and Postgres. The Rails/Postgres version of the single-asset reviewer is `projects/fund-flyer-claim-review-rails`; this demo is a Python port of the workflow layer so it runs in the repo's Python CI. Moving the store to Postgres and the UI to React are the obvious next steps, not done here.
- `desk.py` holds workflow rules; `audit.py` the hash chain, CSV/PDF export and verification; `seed.py` the synthetic data (5 assets, 6 past decisions, 1 open escalation).
- Roles (marketing, compliance, legal) are enforced by the API but the picker is not authentication.
- Run: `pip install -e ".[dev]" && uvicorn luthordesk.api:app`. Tests: `pytest -q`.
