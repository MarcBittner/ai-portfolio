# Pull request security gate with owned, expiring exceptions

A pull request with a vulnerable dependency or a leaked secret fails, and the page says why in plain words. Merging anyway takes an exception with a named owner, a reason, a ticket and an expiry date. Every run is written to a hash-chained log that an auditor can read as SOC 2 evidence.

**Live demo:** https://pr-security-exception-gate.demo.tanglement.ai (fictional repositories and scanner output, no sign-in)

## What it shows

The setting is a made-up salon and spa booking platform with three repositories: a Kotlin booking API, a TypeScript checkout web app, and a Python repository where the Support and Onboarding teams keep their own automations. Each pull request comes with findings from three kinds of scanner: dependency scan, secret scan and static analysis.

- Critical and high findings block the merge. Medium findings are shown as warnings.
- An exception lets a blocking finding through only while it is valid: a person's email as owner, a reason, a tracking ticket, and an expiry no further out than the policy allows (14 days for critical, 30 for high). On the day it expires, the gate fails again.
- A secret the scanner confirmed is live can never be excepted. It has to be rotated and moved to the secrets store.
- Every run, pass or fail, is appended to an evidence log with the commit, the verdict, the SOC 2 control each finding maps to and the exceptions used. Each record carries the hash of the one before it, so an edited record breaks the chain. The log downloads as JSON lines.

The merge decision always comes from code. The model only writes the explanation for the pull request author, who may be on the Support team rather than in engineering, and that answer is rejected if it cites a finding that did not fail.

## Try it (about 3 minutes)

1. Open the live page. The vulnerable-dependency pull request is already checked and fails on two findings.
2. Click the buttons under **Try it** in order:
   - **Clean pull request**: passes and is still logged.
   - **Live secret in a Support automation**: fails; add an exception for it and run the gate again to see it refused.
   - **Exception with owner and expiry**: the lodash finding passes under an owned 21-day exception; the medium finding stays a warning.
   - **Expired exception**: the same exception, three days past its date, fails.
3. Request your own exception with the form: leave the owner empty, or ask for 60 days on a critical finding, and read why it is refused.
4. Tick **also ask the shared free model** on a failing pull request. The page labels which model tier answered and whether its answer was verified.
5. Look at the **SOC 2 evidence log** (hash chain intact) and press **Run the labelled-case eval**.

## Why it is built this way

- The policy is a few lines of data and plain code, so the same pull request and exception register always give the same verdict.
- Exceptions are records with an owner and an end date, not a suppression comment in the code. A missing field is a rejected exception, never a silent pass.
- The evidence is produced by the gate itself on every run, so audit evidence is a by-product of shipping rather than a quarterly scramble.
- `./run.sh eval` checks 13 labelled pull request and exception combinations against `baseline.json` and fails on a regression.

## Run locally

```bash
cd projects/pr-security-exception-gate
./run.sh setup && ./run.sh test
./run.sh serve        # http://127.0.0.1:8041
./run.sh eval
```

Set `LLM_GATEWAY_URL` to the shared gateway to enable the model explanation; without it the page uses the deterministic explanation only.

## Technical details

- Python 3.11, FastAPI, one static page; no database. The evidence log is in memory and capped at 500 records.
- `src/pr_security_exception_gate/data.json`: policy, pull requests with normalised findings, guided steps, labelled eval cases.
- `core.py`: `gate()` applies the policy, `validate_exception()` lists every problem with an exception, `EvidenceLog` appends SHA-256 chained records and `verify_chain()` re-checks them, `verify()` checks the model's citations against the failing findings.
- API: `POST /api/gate`, `GET /api/evidence`, `GET /api/evidence.jsonl`, `GET /api/eval`, `GET /health`.
- Container: `Dockerfile`, port from `$PORT`, 256 MB.
