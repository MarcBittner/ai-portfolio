# pitr-recovery-drill-desk

A restore drill desk for PostgreSQL. An incident comes in ("a batch job deleted rows at 14:07"); the desk reads the backup and WAL-archive catalog, picks the base backup, checks that the WAL chain is unbroken, and says exactly how far you can recover, how much data you lose, and whether the restore fits the recovery time objective. It then writes the runbook. A model drafts the status note and proposes better backup settings, and code checks both before you see them. Nothing is executed.

**Live:** https://pitr-recovery-drill-desk.demo.tanglement.ai · all catalogs are generated and fictional.

## Try this (about three minutes)

1. **Clean recovery.** The first incident is selected. Press "Plan the restore": full recovery, the backup that was chosen, the time estimate, and a runbook of `pgbackrest` and `systemctl` commands.
2. **Ask the model for the note.** The model's two sentences are kept only if they cite the same backup id and recovery time as the plan. Otherwise the rule-written text is shown and the page says why.
3. **A hole in the archive.** Pick incident 2. Three WAL segments are missing, so recovery stops before them and the page states the minutes of lost data.
4. **Backup failed.** Pick incident 3. The plan falls back a day and the estimate goes over the recovery time objective.
5. **Too late, and stalled archiver.** Incidents 4 and 6: no retained backup can reach the moment, and an archiver that stopped at 13:20.
6. **Settings.** Pick incident 5 (2.4 TB). The settings panel shows the worst case missing the objective. Press "Ask the model to propose settings": the proposal is re-evaluated by code and rejected if it still misses.
7. **Eval tab.** Six incident types, eight seeds each, scored against the damage that built each catalog.

## Why it is built this way

- Code decides, the model narrates and proposes. Backup choice, the WAL-chain check and the time estimate are deterministic and tested. The model writes prose and suggests settings; both are validated.
- A recovery plan is only as good as the last proven restore, so the drill is the product: every plan ends with data-level checks, and approving it is an audited, simulated action.
- Honest labels: the page names the model that answered, or says rules wrote the text.

## Run it locally

```bash
cd projects/pitr-recovery-drill-desk
pip install -e ".[dev]"
PYTHONPATH=src uvicorn pitrdesk.api:app --port 8080
PYTHONPATH=src python -m pitrdesk.evaluate     # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on the model steps. Without it everything else is identical.

## Technical details

- Python 3.11, FastAPI, one static page, in-memory state, 256 MB container, `GET /health`.
- `catalog.py` builds a seven-day set of daily base backups and a 5-minute WAL archive, then damages it (missing segments, a failed backup, a stalled archiver, an aged-out target). Each scenario records its own ground truth from the damage, not from the planner.
- `planner.py` evaluates every usable base backup, walks the segments from its start to the incident, and keeps the backup that reaches furthest, newest first on ties. Restore time is size over (150 MB/s per job times jobs), replay is replayed span at 12x real time, plus 10 minutes of verification. These rates are fixed assumptions of the demo, not measurements.
- `policy.py` computes worst-case RPO (archive timeout) and RTO (restore plus a full backup interval of replay) and searches a small grid for the cheapest compliant settings. A model proposal must be integers on that grid and must pass the same evaluation.
- The shared gateway is reached through `llm.py`; answers from its offline tier are treated as unavailable.
- Eval: 6 scenarios x 8 seeds, per-class verdict, recoverable-until, backup choice and settings fix; the gate requires all 1.00.
