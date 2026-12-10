# model-upgrade-rollback-installer

A model company's software often runs inside the customer's own data platform, so every release has to upgrade safely with nobody from the company watching. This is that upgrade, for a clinical risk model in a hospital: check the environment, migrate the database, run the new version beside the old one on the hospital's own patients, score the whole population, switch over, and put everything back if anything is not healthy.

**Live:** https://model-upgrade-rollback-installer.demo.tanglement.ai. All patients are synthetic, the database and migrations are real SQL, and the cluster is simulated.

![A rolled back upgrade](docs/screenshot.png)

## Try it in three minutes

1. The page opens on a **regional hospital**. Press **Approve and upgrade**. The release passes its own test cohort, fails on the hospital's patients, and is rolled back. The database hash after is identical to the hash before.
2. Press **Add the unit mapping to this site's config and upgrade again**. The hospital reports a lab value in different units. With the mapping, the upgrade goes through.
3. Pick the **multi-hospital network** and upgrade. A batch runs out of memory; the backfill halves it and resumes from the last checkpoint.
4. Pick **two releases behind**, or use **Break something** (altered bundle, a migration that drops a column, a version that never becomes ready). Each is stopped or reverted, with the reason.
5. Press **Write the note** for the handoff to the customer's team, then **Run the eval**.

## Why it is built this way

- **Test on their data, not only ours.** A shipped test cohort is always in the vendor's units and formats. The shadow check compares old and new scores on the customer's own patients before any traffic moves.
- **Migrations only add.** The old version has to keep reading the database, or there is no way back. A release that drops or renames anything is refused in preflight.
- **Rollback is proved.** The schema and every row are hashed before the upgrade and compared after the rollback.
- **Failures that can be recovered are recovered.** Out of memory is not a reason to roll back: the backfill is checkpointed and resumes with a smaller batch.
- **Code decides, the model narrates.** The language model only words the handoff note. A note with a new number, or one that claims the opposite of what happened, is replaced by a template.

## Run it

```bash
cd projects/model-upgrade-rollback-installer
pip install -e ".[dev]"
uvicorn upgrader.api:app --port 8080     # open http://127.0.0.1:8080
pytest -q
python -m upgrader.evaluate
```

## Technical details

- Python, FastAPI, SQLite. One in-memory database per run with 6,000 to 60,000 synthetic patients.
- `upgrade.py`: preflight (bundle digest, upgrade path, migration is additive, worker memory), shadow health checks, checkpointed backfill, cutover, rollback.
- The two model versions are small logistic functions with made-up weights. 1.5 drops a unit conversion that 1.4 had, which is the planted regression.
- Latency, readiness and worker memory are simulated; the SQL, the scoring, the comparisons and the hashes are computed on each run.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the handoff note is a template and the page says so.
- Not a medical device and not trained on any patient data.
