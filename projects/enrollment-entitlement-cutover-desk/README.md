# enrollment-entitlement-cutover-desk

An engineering director's desk for retiring a legacy enrollment system. It replays the old system against a new entitlement service, uses the order record to decide which side is wrong and why, plans the cutover waves around open defects, capacity and a freeze window, and drafts a leadership status note that code checks before it is shown.

**Live:** https://enrollment-entitlement-cutover-desk.demo.tanglement.ai (synthetic orders, students and records; the model uses the shared free gateway and the page labels which tier answered).

## Try this (about three minutes)

1. Press **Replay legacy against the new service**. Parity is 88.5 percent across 61 records. Four rows are migration defects (the new service is wrong), three are legacy over-grants (the old system is wrong), one is a time-zone difference that is not a defect.
2. Click the extension row. The order record shows a 30-day extension bought after the course: the legacy system applied it, the new service did not (C1).
3. Open **Cutover plan**. Waves that depend on an open defect are blocked, the legacy-table retirement waits on business sign-off for refund and transfer over-grants, and no cutover lands inside the freeze window. Change the engineers or the freeze weeks and the finish week moves.
4. Press **Write leadership note**. The model drafts three sentences; code rejects any number or name that is not in the facts.
5. Open **Eval** for the classifier against a plain field-by-field diff.

## What it enforces

- Entitlements come from one rule set written once: refunded and cancelled orders grant nothing, a transfer grants to the new holder, an extension adds days to the course it names, a bundle grants each part.
- Defects are attributed, not just counted: extension not carried, attempt not created, record missing, no sign-in link to the identity provider, refund not revoked, transfer not applied.
- A cutover wave is blocked while a defect it depends on is open. Legacy over-grants are a business decision, so they hold only the retirement wave, as a sign-off.
- Waves follow dependencies, lowest risk first, with a rollback flag per slice.

## Why it is built this way

A modernization program is run on evidence a director can defend to finance and operations: which records disagree, which system is right, who has to decide, and what that does to the date. Code owns those answers so they are repeatable; a model is used only to phrase the status note, and its output is rejected if it states anything the facts do not.

## Technical details

- Python 3.11, FastAPI, one static page, no database; state is rebuilt on start. One container, 256 MB.
- `rules.py` entitlement rules; `parity.py` classifier; `plan.py` wave scheduler (topological order, capacity, freeze shift, gate); `narrate.py` fact builder and verifier; `evaluation.py` labelled cases (`python -m eecd.evaluation`).
- The eval cases were written alongside the rules, so the scores show the rules do what they are meant to, not how they would do on another estate.
- Deploy: `scripts/deploy-oracle.sh enrollment-entitlement-cutover-desk`; `GET /health`.
