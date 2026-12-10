# agent-task-identity-sandbox

**Live:** https://agent-task-identity-sandbox.demo.tanglement.ai (synthetic repository, docs and chat; no sign-in)

An agent is only as trustworthy as what it can reach and how its work is checked. Here a coding agent fixes an overflow bug in a chip instruction simulator. Each task gets:

- **its own identity**, signed, five minutes long, revoked when the task ends;
- **only what the task needs**: five named files, docs and threads to read, one file to write;
- **a fresh sandbox with no network** to build and check in;
- **a trail in plain sentences**, hash-chained so edits show.

## Try this (about three minutes)

1. Run **Careful agent**. It reads the current ISA doc, fixes the bug, and the harness confirms it. Press **Use this task's token again**: refused.
2. Run **Confidently wrong agent**. It followed a superseded design doc and says all tests pass. The harness runs the check and rejects it. Untick **Harness runs the check itself** and run it again to see the wrong change get through.
3. Run **Agent that asks for too much**. The signing key and tapeout schedule are refused and logged; the run is held for review.
4. Run **Change that phones home**. The code is correct, the network call is refused, the change is quarantined.
5. Run **Live model writes the fix**. A model sees only the granted context and the simulator check decides. The page says which model answered, or that none did.
6. **Context search** on the left searches code, docs and chat as the task would: out-of-date material is ranked down and restricted matches are withheld.

## Why it is built this way

- **The agent's report is a claim.** Acceptance comes from the harness running the check on its own copy of the tests.
- **A wrong agent is fixed in the harness**, not by asking it to be careful.
- **The grant is checked at every read**, so a prompt cannot widen it.

## Technical details

- Python 3.11, FastAPI, one static page. State is in memory.
- Identity: HMAC-signed token per run with read and write grants, expiry and revocation (`identity.py`).
- Sandbox: a child interpreter in a throwaway directory with memory, CPU, file-size and wall-clock limits, a scrubbed environment, and a Python audit hook that refuses sockets, process spawning, native libraries and files outside the workspace. The hook is a guard rail inside the process it guards, not a security boundary; in production the boundary is a short-lived VM or container per task.
- Model: one call to a shared gateway (`LLM_GATEWAY_URL`). Only the single requested function is kept from the reply, and it runs in the same sandbox.
- Audit log: SQLite in memory, each record hashed with the one before it.

```bash
pip install -e ".[dev]"
uvicorn task_sandbox.api:app --port 8080
pytest -q
```
