# windows-patch-rollout-guardian

A working slice of the tool an endpoint platform engineer wants during a Windows patch release. It answers one question that a management console cannot: *are the devices actually healthy, or does the console just say so?*

The fleet is synthetic and fictional: 72 Windows 11 devices in four rollout rings. The console view (an Intune-style compliance state) and the endpoint-agent view (an osquery-style inventory) are kept separately, and they disagree on purpose.

## Try it (about three minutes)

1. Open the app. The ring gate shows the broad ring at **88.9% compliant** on the console and **50%** on the agents, and the release is halted.
2. Press **Lower pilot threshold to 80**. The pilot ring opens, and the broad ring is now what blocks the later rings.
3. Press **Break the policy**. The policy check rejects it with reasons (rings out of order, a wider ring with a lower threshold), the way a pull-request check would.
4. **Failures**: devices are grouped by cause. Write the incident update offline, or with the model. If the model invents a device, a code, a number or an action, the draft is rejected, the reason is shown, and the offline text is used.
5. Propose a fix, approve it, and read the audit log. The apply step is simulated.
6. **osquery**: ask "which devices are behind the target build". The query is linted, run, and the answer shows how many hosts have no fresh result. Type a bad query (`SELECT * FROM hosts`, or a `file` scan) to see the linter refuse it.
7. **Eval**: four labelled suites with a gate.

## Why it is built this way

- **Reported status is not health.** The ring gate counts a device as successful only when the agent shows the target build. A device whose agent has gone quiet counts as unverified, not as passing.
- **Rings are policy, kept as a file.** The policy is JSON that can be diffed and reviewed. It is linted before use: canary on day 0, offer days increasing, no wider ring accepting a lower success rate.
- **Code decides, the model drafts.** Verdicts and counts come from tested code. The model may write the question-to-SQL step and the incident update, and both are checked afterwards.
- **Empty is not healthy.** Query results state how many hosts could not report, so an empty list is not read as a clean fleet.
- **Safe retries.** Each remediation has a retry limit, a backoff, a first-batch cap and an escalation path. Nothing runs without an approval.

## Run it

```bash
cd projects/windows-patch-rollout-guardian
pip install -e ".[dev]"
PYTHONPATH=src uvicorn patchguard.api:app --port 8080    # http://127.0.0.1:8080
python -m patchguard.evaluate                             # offline eval and gate
pytest -q
```

Set `LLM_GATEWAY_URL` to the shared gateway to enable the model buttons; the page names the tier that answered and says when it fell back. Docker: `docker build -t patchguard . && docker run -p 8080:8080 patchguard` (reads `$PORT`, serves `GET /health`).

## Known limits

- The fleet and its failures are generated to be instructive. The eval measures regressions in the checks, not accuracy on a real tenant.
- No real Intune, Fleet or osquery connection exists. The tables follow osquery's names (`os_version`, `patches`, `bitlocker_info`, `programs`) and are served from in-memory SQLite.
- The apply step is simulated. The audit log and proposals are shared by every visitor and reset on restart.
- Version strings are compared as text; that holds for the equal-width builds in this fleet.

## Technical details

- Python 3.11, FastAPI, stdlib `sqlite3`, one static page. One container, no external services.
- `fleet.py`: deterministic device generator and the osquery-style tables. `drift.py`: classes `healthy`, `not-yet-due`, `failed-update`, `reboot-stuck`, `unverified`, `security-drift`; stale means no agent report for over 72 hours.
- `policy.py`: schema and ordering lint, then per-ring decision (`healthy`, `hold` below the success threshold, `halt` above the failure cap, `scheduled` before the offer day); a ring is gated by the first earlier ring that holds or halts.
- `osq.py`: lint rules `not-read-only`, `select-star`, `expensive-table`, `unknown-table`, `too-many-joins`, `unbounded-table`, `interval-too-short`; read-only execution with a 200-row cap; seven question templates; model SQL goes through the same linter.
- `triage.py`: clusters by error code, a five-action runbook catalog, and `guard()`, which checks device ids, error codes, numbers and the single `ACTION:` line against the cluster.
- `evaluate.py`: 14 linter cases, 7 question cases (expected hosts computed from device records), 7 draft-guard cases, 8 classification cases; `baseline.json` is the gate; `--write-baseline` regenerates it.
