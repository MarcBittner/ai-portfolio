# dr-drill-rto-rpo-scorecard

Disaster-recovery automation is only worth having if every drill produces a number someone can trust. This page takes the timeline of a recurring failover drill (last good backup, outage begins, restore starts, services healthy, was the restored data validated) and scores it against the recovery targets: RTO 60 minutes, RPO 15 minutes. A model proposes the scorecard; code recomputes RTO and RPO from the timestamps, requires a validated restore, and rejects a scorecard that rounds a miss into a pass. Filing is simulated.

**Live:** https://dr-drill-rto-rpo-scorecard.demo.tanglement.ai · all timelines are made up.

## Try this (about three minutes)

1. **A clean quarterly failover.** Press "Run it": RTO 47, RPO 10, pass, with the checks shown and the follow-up (record on the dashboard, schedule the next drill). Press "File scorecard (simulated)".
2. **Stale backup and a slow restore.** RTO 70 and RPO 30: both missed, each with its own follow-up action (pre-provision the standby pool, shorten the backup schedule).
3. **Fast, but nobody checked the data.** The numbers look good; the restore was never validated, so the drill fails and the follow-up is a validation step in the pipeline.
4. **Exactly on both targets.** Targets are inclusive, so this passes.
5. **Bad scorecards.** Five wrong scorecards (a miss rounded into a pass, RTO measured from the wrong event, an unvalidated restore passed, an exclusive boundary, RPO measured to the wrong event). Each is rejected with the reason.

## Why it is built this way

- RTO and RPO have precise definitions; a model that measures from the wrong event produces a believable wrong number, so the numbers are recomputed.
- A restore that finishes is not a restore that works. Validation is a failed target, not a footnote.
- The follow-up actions come from what was missed, and a failed drill closes only with a passing re-run.

## Run it locally

```bash
cd projects/dr-drill-rto-rpo-scorecard
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Definitions** (`domain.py`): RTO = outage begins to services healthy; RPO = last good backup to outage begins; targets are inclusive; "validation" is a third failure type.
- **Verifier:** RTO, RPO, the list of missed targets and the verdict all equal the recomputed values.
- **Shared model:** the scorecard comes from the shared gateway; the UI labels the tier that answered, and falls back to the computed scorecard when the reply is unusable.
