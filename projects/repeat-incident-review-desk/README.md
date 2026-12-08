# repeat-incident-review-desk

An incident that happens twice is usually not bad luck: someone wrote a fix down and nobody checked that it worked. This desk replays an incident history and says, for each new incident, whether it is a process failure (an earlier fix was still open, late, or closed without proof), a recurrence despite a verified fix (the fix was too narrow), or a genuinely new failure mode. A model words the one-line decision for the postmortem; code checks that line against the evidence before it is shown.

The data is a made-up identity-verification platform: 9 past incidents, 4 new ones, 12 action items, five on-call engineers. Nothing is real.

**Live:** https://repeat-incident-review-desk.demo.tanglement.ai

## Try it (about three minutes)

1. **Incidents.** N1 and N3 are process failures, N2 is a recurrence despite a verified fix, N4 is new. The open-actions table lists what was never verified, longest overdue first: A01, a vendor limit promised in April.
2. **Review N1** and press **Draft decision line**. The page says which model tier answered. Code accepts the line only if it cites the earlier incident (P01) and the action it turns on (A01), names the owning team and a mechanism, adds no figures that are not in the facts, and does not blame a person. A rejected draft is shown, with the reason.
3. **Review N2.** Two certificate fixes were verified and certificates still expired, so the finding is about the scope of the fix and its check, not about follow-through.
4. **Review N3.** An agent-written change was reviewed only by the engineer who ran the agent. The SOC 2 table shows the evidence a reviewer would sample (CC7.3 to CC7.5): N1's postmortem is a day late, N2 is Sev 1 with no customer notice on record.
5. **Action lint.** "Be more careful with certificates" fails. An action item with an owner, a due date, a mechanism and "verified by ..." passes.
6. **Check the checks.** The 13 incidents are replayed using only what existed on each incident's own date and compared with hand-set labels; the draft guard is exercised with scripted model replies.

## Why it is built this way

- **Code decides, the model words.** Verdicts, lateness, SOC 2 gaps and on-call flags are plain functions. The model writes two sentences and cannot change a verdict.
- **"Closed" is not "fixed".** An action counts only once its check has passed. That one rule is what separates a process failure from a recurrence.
- **A bad draft is shown as rejected**, not silently replaced, so you can see whether the model helps.
- **Agents are held to the same review rule as people.** The policy check asks for a reviewer other than the operator; it is not an AI-specific rule.
- **Small on purpose.** One container, no database, no accounts.

## Technical details

- Python 3.11, FastAPI, one static page. API: `GET /health`, `GET /api/state`, `GET /api/incident/{id}`, `POST /api/draft/{id}` then `GET /api/job/{id}`, `POST /api/lint`, `GET /api/oncall`, `GET /api/check`.
- Verdict rule (`engine.analyse`): for each contributing factor of an incident, take earlier incidents with the same factor and their actions for it, with status as of the incident's date (open, overdue, closed-unverified, verified). Any non-verified prior, or a prior with no action, gives PROCESS; all verified gives RECURRENCE; no prior gives NEW. The incident takes its worst factor.
- SOC 2 evidence: severity and detection (CC7.3), response and customer notice for Sev 1-2 (CC7.4), postmortem within 5 business days and action owners and dates (CC7.5). The review date is fixed at 2026-11-20.
- On-call flag: 25 or more pages or 10 or more after-hours pages in 30 days.
- Draft check (`draft.verify`): rejects blame words, ids not in the facts, figures not in the facts, a missing owning team, no mechanism word; for a process failure or recurrence it requires the cited action and incident; for a new failure mode it forbids calling it a repeat.
- Model access goes through the shared llm-gateway (`LLM_GATEWAY_URL`), temperature 0, 90 tokens, polled as a background job. On the gateway's offline tier no draft is produced and the page says so.
- Labels for the replay were written by the author, so it is a regression gate for the rules, not a measurement on other teams' data.
- Tests: `pytest -q` (engine, draft check, API with a stubbed gateway). Lint: `ruff check src tests`.
- Deploy contract: `Dockerfile`, `$PORT`, `GET /health`, `oracle.conf` (192 MB).
