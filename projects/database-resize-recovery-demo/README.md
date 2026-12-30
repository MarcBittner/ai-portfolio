# Database resize recovery drill

A customer's database moves to a larger one while their app keeps writing. Break any of the six steps and
see what retries, idempotency keys, a write pause and rollback leave behind.

The tenant, databases and rows are made up. The cloud is simulated: no AWS account is connected.

**Live demo: [database-resize-recovery-demo.demo.tanglement.ai](https://database-resize-recovery-demo.demo.tanglement.ai)**

## Try it

1. Press **Run the resize** with all four safeguards on: the customer is safe.
2. Switch off **Idempotency key on every step** and run again: a second database is left running.
3. Press **Try every failure** to run six steps against three failures.

## How it works

- `core.py` holds the six steps, their undos, the three failures and the checks on the end state: every
  accepted row is served, writes are not left paused, nothing is left without an owner, nothing is half done.
- After the app points at the new database the drill goes forward instead of undoing, because going back
  would lose writes.
- Limits: one operation, a simulated cloud in memory, one failure per run, no AWS calls.

## Run

```
pip install -e '.[dev]'
pytest
uvicorn resize.api:app --app-dir src --port 8080
```
