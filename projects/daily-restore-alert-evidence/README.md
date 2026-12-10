# daily-restore-alert-evidence

Can you prove today that your backups restore and your alerts reach someone? This job answers that every morning for several regulated cloud environments, and writes the answer as a record a machine can read.

**Live:** https://daily-restore-alert-evidence.demo.tanglement.ai · all environments and data are made up.

## Try it (about three minutes)

1. **A bad morning** loads by default. One backup restores but is missing rows, one alert fires and pages a rotation with nobody on it, and one environment never reported, so it counts as unproven.
2. **Read a failure.** Each one shows what was found and the runbook change that stops it happening again. Press **Draft on-call note** to have a model write the handover.
3. **Everything looks green.** A raised alert threshold, an old backup and a slow restore: nothing errored, and all three are caught.
4. **Break something yourself** with the two drop-downs.
5. **The evidence record.** Show the OSCAL-style JSON, verify the hash chain, then edit a record and watch the check name the record that changed.
6. **Check the checks.** Every fault, on every environment, must be flagged by the right check and no other.

## Why it is built this way

- **A backup is not proven until it has been restored.** The job restores into an empty database and compares row counts and checksums with the manifest written at backup time.
- **An alert is not proven until it reaches a person.** A known bad signal is followed through the rule, any silence, the route and the on-call schedule.
- **No result is not a pass.** A check that did not report is shown as unproven.
- **Solve it once.** One service standard applies to every environment; a client states only what differs.
- **Code decides, the model words.** Pass or fail never comes from a model. A draft note that adds a number or suggests weakening a check is thrown away, and the page says so.

## Run it locally

```
pip install -e '.[dev]'
pytest -q
python -m restore_evidence.job          # the fault test set
uvicorn restore_evidence.api:app --app-dir src --port 8080
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint for model-written notes. Without it the notes are written by code.

## Technical details

- Python 3.11, FastAPI, one static page. No database server and no stored state.
- Restores run in SQLite (`serialize` / `deserialize`, `PRAGMA integrity_check`, per-table SHA-256). Restore duration is modelled from the stated database size and a fixed throughput.
- The alert test evaluates a threshold rule minute by minute over an injected error-rate signal. No real pager is called.
- Control references (CP-9, CP-9(1), CP-10, SI-4, SI-4(5), IR-4) are an illustrative mapping to NIST SP 800-53, not an official crosswalk.
- The export follows the layout of OSCAL 1.1.2 assessment results and is not validated against the official schema.
- Records are hash-chained, which shows edits to a stored copy. It is not a signature; a real deployment would sign the head hash and keep it in write-once storage.
- In production the two checks would call the cloud's backup service restore API and the paging provider's test event, with the same pass rules.
