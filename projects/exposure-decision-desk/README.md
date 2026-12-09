# Exposure decision desk

Security teams get thousands of findings. This answers three questions about each one: fix it now, can it wait, and how do you defend that choice to a board or an auditor.

Live: https://exposure-decision-desk.demo.tanglement.ai

## Try it (about three minutes)

1. Open the page. The list is already ranked. Compare it with the severity column: a medium finding that was actually exploited sits above a "critical" one on an isolated machine.
2. Click the top row to see the route to a critical system and the score, part by part.
3. Press **Write board justification**. A model writes two sentences from the evidence (the free CPU model can take a minute or more).
4. Press **Show a bad draft being caught** to see a made-up figure rejected.
5. Pick a **Can wait** row, propose accepting the risk, then try to approve your own proposal.
6. At the bottom: the ranking check, and a 90-day scorecard, on-call load and first-release cut for the team that would own this.

## Why it is built this way

- **Proof outranks severity.** Whether an exploit worked here tells you more than a generic severity number.
- **Code decides, the model explains.** Verdicts come from short, tested rules. A draft with a number or id that is not in the evidence, or that argues against the verdict, is not shown.
- **Accepting risk takes two people**, and a proven exploit cannot be accepted at all.
- **Everything is fictional**: the estate, the exploit results and the team figures.

## Technical details

- Python 3.11, FastAPI, SQLite in memory, one static page. No external database.
- Ingest: inventory, scanner and exploit-test events applied by key, so redelivery and ordering do not matter. It is a replayed list at startup, not a running queue.
- Attack paths: a recursive SQL query over an edge table, shortest route to a critical asset. A graph database would be the next step at real scale.
- Score: severity, likelihood (exploit probability and known-exploited flag), proof, reach and business weight, in `src/exposuredesk/engine.py`.
- Eval: 14 hand-labelled findings, recall per class beside a severity-only baseline. The weights were tuned on this same set, so it guards against regressions and says nothing about accuracy elsewhere.
- Model calls go through `LLM_GATEWAY_URL`. The page names the tier that answered; with no model it shows a template and says so.
- Draft checks are string checks. They catch invented figures, invented ids and obvious reversals, not every wrong sentence.
- Acceptance records are in memory and reset on restart. There is no sign-in; the proposer and approver names stand in for real identities.

```
pip install -e ".[dev]" && pytest -q
uvicorn exposuredesk.api:app --port 8080
```
